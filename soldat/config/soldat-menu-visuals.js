(function (root) {
  "use strict";

  var GUNS = [
    "1.png", "2.png", "3.png", "4.png", "5.png", "6.png", "7.png",
    "8.png", "9.png", "0.png", "10.png", "knife.png", "chainsaw.png", "law.png"
  ];
  var MODES = {
    "0": "Deathmatch", "1": "Pointmatch", "2": "Teammatch", "3": "Capture the Flag",
    "4": "Rambomatch", "5": "Infiltration", "6": "Hold the Flag"
  };
  var KEY_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
    ["Z", "X", "C", "V", "B", "N", "M"],
    ["TAB", "MOUSE1", "MOUSE3"]
  ];

  function resourcesPath() {
    if (root.SOLDAT_RESOURCES) return root.SOLDAT_RESOURCES;
    if (typeof process !== "undefined" && process.resourcesPath) return process.resourcesPath;
    return "";
  }

  function fsApi() {
    if (typeof require === "function") return require("fs");
    return null;
  }

  function readBytes(file) {
    var fs = fsApi();
    if (!fs) return null;
    try { return fs.readFileSync(file); } catch (err) { return null; }
  }

  function loadImage(folder, name) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error("missing " + folder + "/" + name)); };
      var bytes = null;
      if (resourcesPath()) {
        var path = require("path");
        bytes = readBytes(path.join(resourcesPath(), folder, name));
      }
      if (bytes) img.src = URL.createObjectURL(new Blob([bytes], { type: "image/png" }));
      else img.src = folder + "/" + name;
    });
  }

  function loadMap(name) {
    var fs = fsApi();
    if (fs && resourcesPath()) {
      var path = require("path");
      var file = path.join(resourcesPath(), "Soldat Client.app", "Contents", "MacOS", "maps", name + ".pms");
      try { return Promise.resolve(fs.readFileSync(file)); } catch (err) {}
    }
    return fetch("/api/map/" + encodeURIComponent(name)).then(function (res) {
      if (!res.ok) throw new Error("map " + name);
      return res.arrayBuffer();
    }).then(function (buf) { return new Uint8Array(buf); });
  }

  function loadBots() {
    var fs = fsApi();
    if (fs && resourcesPath() && root.SoldatConfig && SoldatConfig.listBots) {
      return Promise.resolve(SoldatConfig.listBots(fs, resourcesPath()));
    }
    return fetch("/api/bots").then(function (res) {
      if (!res.ok) throw new Error("bots");
      return res.json();
    });
  }

  function u8(view, state) { return view[state.pos++]; }
  function u16(view, state) {
    var v = view[state.pos] | (view[state.pos + 1] << 8);
    state.pos += 2;
    return v;
  }
  function i32(view, state) {
    var v = view[state.pos] | (view[state.pos + 1] << 8) | (view[state.pos + 2] << 16) | (view[state.pos + 3] << 24);
    state.pos += 4;
    return v;
  }
  function f32(view, state) {
    var buf = view.buffer.slice(view.byteOffset + state.pos, view.byteOffset + state.pos + 4);
    state.pos += 4;
    return new DataView(buf).getFloat32(0, true);
  }
  function skip(state, n) { state.pos += n; }
  function readString(view, state, max) {
    var n = u8(view, state);
    var chars = [];
    for (var i = 0; i < max; i++) chars.push(view[state.pos + i]);
    state.pos += max;
    return String.fromCharCode.apply(null, chars.slice(0, n));
  }

  function readMapColor(view, state) {
    var b = u8(view, state), g = u8(view, state), r = u8(view, state), a = u8(view, state);
    return [r, g, b, a];
  }

  function hiddenPoly(type) {
    return type === 24 || type === 25;
  }

  function parseMap(bytes) {
    var view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    var state = { pos: 0 };
    i32(view, state);
    var name = readString(view, state, 38);
    readString(view, state, 24);
    var top = readMapColor(view, state);
    var bot = readMapColor(view, state);
    i32(view, state);
    skip(state, 4);
    i32(view, state);
    var npoly = i32(view, state);
    var polys = [];
    for (var i = 0; i < npoly; i++) {
      var verts = [];
      for (var v = 0; v < 3; v++) {
        var x = f32(view, state);
        var y = f32(view, state);
        skip(state, 8);
        var b = u8(view, state), g = u8(view, state), r = u8(view, state), a = u8(view, state);
        skip(state, 8);
        verts.push({ x: x, y: y, r: r, g: g, b: b, a: a });
      }
      skip(state, 36);
      var type = u8(view, state);
      polys.push({ verts: verts, type: type });
    }
    return { name: name, top: top, bot: bot, polys: polys };
  }

  function drawMap(canvas, map) {
    var ctx = canvas.getContext("2d");
    var w = canvas.width;
    var h = canvas.height;
    var grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "rgb(" + map.top[0] + "," + map.top[1] + "," + map.top[2] + ")");
    grad.addColorStop(1, "rgb(" + map.bot[0] + "," + map.bot[1] + "," + map.bot[2] + ")");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    map.polys.forEach(function (poly) {
      if (hiddenPoly(poly.type)) return;
      poly.verts.forEach(function (p) {
        if (p.x < minX) minX = p.x;
        if (p.y < minY) minY = p.y;
        if (p.x > maxX) maxX = p.x;
        if (p.y > maxY) maxY = p.y;
      });
    });
    if (!isFinite(minX)) return;
    var pad = 8;
    var scale = Math.min((w - pad * 2) / Math.max(1, maxX - minX), (h - pad * 2) / Math.max(1, maxY - minY));
    var ox = (w - (maxX - minX) * scale) / 2;
    var oy = (h - (maxY - minY) * scale) / 2;
    map.polys.forEach(function (poly) {
      if (hiddenPoly(poly.type)) return;
      var c = poly.verts[0];
      ctx.beginPath();
      poly.verts.forEach(function (p, i) {
        var x = ox + (p.x - minX) * scale;
        var y = oy + (p.y - minY) * scale;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.closePath();
      ctx.fillStyle = "rgba(" + c.r + "," + c.g + "," + c.b + "," + Math.max(0.35, c.a / 255) + ")";
      ctx.fill();
    });
  }

  function botPlayer(bot, teamColor) {
    return {
      Name: bot.Name,
      Main_Color: teamColor || bot.Color1,
      Pants_Color: bot.Color2,
      Skin_Color: bot.Skin_Color,
      Hair_Color: bot.Hair_Color,
      Jet_Color: bot.Color1,
      Hair_Style: bot.Hair,
      Head_Style: bot.Headgear,
      Chain_Style: bot.Chain,
      Sec_Weapon: bot.Secondary_Weapon
    };
  }

  function chosenBots(data, roster) {
    var style = String(data.game.GameStyle);
    var picks = [];
    var next = 0;
    function take(count, teamColor) {
      for (var i = 0; i < count && roster.length; i++) {
        picks.push({ bot: roster[next % roster.length], teamColor: teamColor });
        next += 1;
      }
    }
    if (style === "0" || style === "4") {
      take(Number(data.bots.Random_Bots) || 0, null);
    } else {
      take(Number(data.bots.Random_Bots_1) || 0, "$00C03030");
      take(Number(data.bots.Random_Bots_2) || 0, "$003030C0");
      take(Number(data.bots.Random_Bots_3) || 0, "$00C0C030");
      take(Number(data.bots.Random_Bots_4) || 0, "$0030C030");
      if (style === "1" && picks.length === 0) take(Number(data.bots.Random_Bots) || 0, null);
    }
    return picks;
  }

  function paintBots(host, data) {
    if (!host || !root.SoldatGostekPreview) return Promise.resolve();
    return Promise.all([SoldatGostekPreview.loadAll(), loadBots()]).then(function (parts) {
      var roster = parts[1] || [];
      var picks = chosenBots(data, roster);
      host.innerHTML = "";
      if (!picks.length) {
        host.innerHTML = "<p class='note'>No bots will join this game mode with the current counts.</p>";
        return;
      }
      picks.forEach(function (pick) {
        var wrap = document.createElement("div");
        wrap.className = "bot-card";
        var canvas = document.createElement("canvas");
        canvas.width = 150;
        canvas.height = 190;
        wrap.appendChild(canvas);
        var label = document.createElement("div");
        label.textContent = pick.bot.Name;
        wrap.appendChild(label);
        host.appendChild(wrap);
        SoldatGostekPreview.draw(canvas, botPlayer(pick.bot, pick.teamColor));
      });
    });
  }

  function paintWeapons(host, game) {
    if (!host) return Promise.resolve();
    return Promise.all(GUNS.map(function (name) { return loadImage("guns-gfx", name); })).then(function (images) {
      host.innerHTML = "";
      GUNS.forEach(function (name, i) {
        var on = String(game["Weapon_" + (i + 1)]) === "1";
        var cell = document.createElement("div");
        cell.className = "gun-card" + (on ? "" : " off");
        var img = document.createElement("img");
        img.src = images[i].src;
        img.alt = "";
        cell.appendChild(img);
        host.appendChild(cell);
      });
    });
  }

  function paintGraphics(canvas, graphics) {
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    ctx.fillStyle = "#1c2430";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    var sw = Number(graphics.Screen_Width) || 1600;
    var sh = Number(graphics.Screen_Height) || 900;
    var scale = Math.min((canvas.width - 24) / 1728, (canvas.height - 24) / 1117);
    var dw = 1728 * scale;
    var dh = 1117 * scale;
    var dx = (canvas.width - dw) / 2;
    var dy = (canvas.height - dh) / 2;
    ctx.strokeStyle = "#8aa";
    ctx.strokeRect(dx, dy, dw, dh);
    var ww = Math.min(dw, sw * scale);
    var wh = Math.min(dh, sh * scale);
    ctx.fillStyle = String(graphics.Fullscreen) === "0" ? "#3d6b4f" : "#6b5a3d";
    ctx.fillRect(dx + (dw - ww) / 2, dy + (dh - wh) / 2, ww, wh);
    ctx.fillStyle = "#fff";
    ctx.font = "12px Tahoma, sans-serif";
    ctx.fillText(sw + " x " + sh, dx + 8, dy + 16);
  }

  function paintSound(canvas, sound) {
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    ctx.fillStyle = "#1c2430";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    function bar(y, label, value) {
      var n = Math.max(0, Math.min(100, Number(value) || 0));
      ctx.fillStyle = "#fff";
      ctx.font = "12px Tahoma, sans-serif";
      ctx.fillText(label, 12, y);
      ctx.fillStyle = "#333";
      ctx.fillRect(12, y + 8, canvas.width - 24, 16);
      ctx.fillStyle = "#4caf70";
      ctx.fillRect(12, y + 8, (canvas.width - 24) * n / 100, 16);
    }
    bar(28, "Sound " + (sound.Volume || 0), sound.Volume);
    bar(78, "Music " + (sound.Music_Volume || 0), sound.Music_Volume);
  }

  function paintNetwork(host, data) {
    if (!host) return;
    var slots = Number(data.network.Max_Players) || 8;
    var bots = chosenBots(data, [{ Name: "bot" }, { Name: "bot" }, { Name: "bot" }, { Name: "bot" }, { Name: "bot" }, { Name: "bot" }, { Name: "bot" }, { Name: "bot" }]).length;
    host.innerHTML = "<div class='net-card'><strong>" + escapeHtml(data.network.Server_Name || "Soldat Server") +
      "</strong><div>" + escapeHtml(MODES[String(data.game.GameStyle)] || "Deathmatch") +
      "</div><div>Port " + escapeHtml(data.network.Port) + "</div><div>" + slots +
      " slots, " + bots + " bots</div><div>" + (data.network.Game_Password ? "Password set" : "Open local join") +
      "</div></div>";
  }

  function paintControls(host, controls) {
    if (!host) return;
    var bound = {};
    Object.keys(controls || {}).forEach(function (key) {
      var value = String(controls[key] || "").toUpperCase();
      if (value) bound[value] = key;
    });
    host.innerHTML = KEY_ROWS.map(function (row) {
      return "<div class='key-row'>" + row.map(function (key) {
        return "<span class='key" + (bound[key] ? " bound" : "") + "' title='" + (bound[key] || "") + "'>" + key + "</span>";
      }).join("") + "</div>";
    }).join("");
  }

  function paintMaps(host, mapsText) {
    if (!host) return Promise.resolve();
    var names = String(mapsText || "").split(/\n/).map(function (line) { return line.trim(); }).filter(Boolean);
    host.innerHTML = "";
    return names.reduce(function (chain, name) {
      return chain.then(function () {
        return loadMap(name).then(function (bytes) {
          var card = document.createElement("div");
          card.className = "map-card";
          var canvas = document.createElement("canvas");
          canvas.width = 180;
          canvas.height = 110;
          card.appendChild(canvas);
          var label = document.createElement("div");
          label.textContent = name;
          card.appendChild(label);
          host.appendChild(card);
          drawMap(canvas, parseMap(bytes));
        }).catch(function () {
          var miss = document.createElement("div");
          miss.className = "map-card";
          miss.textContent = name;
          host.appendChild(miss);
        });
      });
    }, Promise.resolve());
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  }

  function refresh(tab, data) {
    if (tab === "Game") return paintWeapons(document.getElementById("game-visual"), data.game);
    if (tab === "Graphics") paintGraphics(document.getElementById("graphics-visual"), data.graphics);
    if (tab === "Sound") paintSound(document.getElementById("sound-visual"), data.sound);
    if (tab === "Network") paintNetwork(document.getElementById("network-visual"), data);
    if (tab === "Controls") paintControls(document.getElementById("controls-visual"), data.controls);
    if (tab === "Bots") return paintBots(document.getElementById("bots-visual"), data);
    if (tab === "Maps") return paintMaps(document.getElementById("maps-visual"), data.maps);
    return Promise.resolve();
  }

  root.SoldatMenuVisuals = {
    MODES: MODES,
    loadMap: loadMap,
    parseMap: parseMap,
    drawMap: drawMap,
    loadBots: loadBots,
    chosenBots: chosenBots,
    paintBots: paintBots,
    refresh: refresh
  };
})(typeof window !== "undefined" ? window : global);

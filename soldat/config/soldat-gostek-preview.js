(function (root) {
  "use strict";

  var SCALE = 4.5;
  var PO_SCALE = 3;
  function stand(x, z) {
    return [-x * PO_SCALE / 1.1, -z * PO_SCALE];
  }
  // First frame of anims/stoi.poa, the standing pose.
  var POINTS = {
    1: stand(1.51294851303101, -0.018487149849534),
    2: stand(-0.799876391887665, -0.0284031257033348),
    3: stand(-1.44869387149811, 1.32401537895203),
    4: stand(0.666110813617706, 1.21960246562958),
    5: stand(0.844995975494385, 2.93657660484314),
    6: stand(-0.547996520996094, 2.79668116569519),
    7: stand(-0.528449952602386, 3.60266947746277),
    8: stand(0.665569484233856, 3.72258114814758),
    9: stand(-0.0813813582062721, 5.15508031845093),
    10: stand(0.963627576828003, 4.75755739212036),
    11: stand(-1.02630841732025, 4.5576343536377),
    12: stand(-0.244037583470345, 6.14176273345947),
    13: stand(1.58468067646027, 4.24346303939819),
    14: stand(-0.871971130371094, 3.90241765975952),
    15: stand(-1.86544513702393, 3.96304512023926),
    16: stand(0.620667815208435, 3.67717790603638),
    17: stand(0.512949645519257, -0.0170292016118765),
    18: stand(-1.79966402053833, -0.00779296876862645),
    19: stand(-2.30331659317017, 4.19165086746216),
    20: stand(0.131297662854195, 3.77972960472107),
    21: stand(0.5, 1),
    22: stand(0.5, 0),
    23: stand(-0.5, 0),
    24: stand(-0.5, 0.5)
  };

  var BODY = [
    { file: "udo.png", p1: 6, p2: 3, cx: 0.2, cy: 0.5, flex: 5, color: "pants" },
    { file: "stopa.png", p1: 2, p2: 18, cx: 0.35, cy: 0.35, color: "none" },
    { file: "noga.png", p1: 3, p2: 2, cx: 0.15, cy: 0.55, color: "pants" },
    { file: "ramie.png", p1: 11, p2: 14, cx: 0, cy: 0.5, color: "shirt" },
    { file: "reka.png", p1: 14, p2: 15, cx: 0, cy: 0.5, flex: 5, color: "shirt" },
    { file: "dlon.png", p1: 15, p2: 19, cx: 0, cy: 0.4, color: "skin" },
    { file: "udo.png", p1: 5, p2: 4, cx: 0.2, cy: 0.65, flex: 5, color: "pants" },
    { file: "stopa.png", p1: 1, p2: 17, cx: 0.35, cy: 0.35, color: "none" },
    { file: "noga.png", p1: 4, p2: 1, cx: 0.15, cy: 0.55, color: "pants" },
    { file: "klata.png", p1: 10, p2: 11, cx: 0.1, cy: 0.3, color: "shirt" },
    { file: "biodro.png", p1: 5, p2: 6, cx: 0.25, cy: 0.6, color: "shirt" },
    { file: "morda.png", p1: 9, p2: 12, cx: 0, cy: 0.5, color: "skin" }
  ];

  var SECONDARY = [
    { file: "deserteagle.png", cx: 0.3, cy: 0.5 },
    { file: "mp5.png", cx: 0.3, cy: 0.3 },
    { file: "ak74.png", cx: 0.3, cy: 0.25 },
    { file: "steyraug.png", cx: 0.3, cy: 0.5 },
    { file: "spas12.png", cx: 0.3, cy: 0.3 },
    { file: "ruger77.png", cx: 0.3, cy: 0.3 }
  ];

  var images = {};
  var loading = null;

  function parseColor(value) {
    var text = String(value || "").trim();
    var named = { clBlack: "000000", clYellow: "ffff00", clWhite: "ffffff", clRed: "ff0000", clBlue: "0000ff" };
    if (named[text]) text = named[text];
    text = text.replace(/^\$/, "").replace(/^#/, "");
    if (text.length === 8) text = text.slice(2);
    if (!/^[0-9a-fA-F]{6}$/.test(text)) text = "8f8f8f";
    return {
      r: parseInt(text.slice(0, 2), 16),
      g: parseInt(text.slice(2, 4), 16),
      b: parseInt(text.slice(4, 6), 16),
      hex: "#" + text.toLowerCase()
    };
  }

  function toSoldatColor(hex) {
    return "$00" + String(hex || "#8f8f8f").replace("#", "").toLowerCase();
  }

  function readBytes(folder, name) {
    if (typeof require !== "function" || typeof process === "undefined" || !process.resourcesPath) return null;
    var fs = require("fs");
    var path = require("path");
    var tries = [
      path.join(process.resourcesPath, folder, name),
      path.join(process.resourcesPath, "app.asar", folder, name)
    ];
    for (var i = 0; i < tries.length; i++) {
      try { return fs.readFileSync(tries[i]); } catch (err) {}
    }
    return null;
  }

  function loadOne(folder, name) {
    var key = folder + "/" + name;
    if (images[key]) return Promise.resolve(images[key]);
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { images[key] = img; resolve(img); };
      img.onerror = function () { reject(new Error("missing " + key)); };
      var bytes = readBytes(folder, name);
      if (bytes) {
        var blob = new Blob([bytes], { type: "image/png" });
        img.src = URL.createObjectURL(blob);
      } else {
        img.src = folder + "/" + name;
      }
    });
  }

  function neededFiles() {
    var files = [];
    BODY.forEach(function (part) { files.push(["gostek-gfx", part.file]); });
    ["hair1.png", "hair2.png", "hair3.png", "hair4.png", "dred.png", "helm.png", "kap.png",
      "lancuch.png", "metal.png", "zlotylancuch.png", "zloto.png"].forEach(function (name) {
      files.push(["gostek-gfx", name]);
    });
    SECONDARY.forEach(function (gun) { files.push(["weapons-gfx", gun.file]); });
    return files;
  }

  function loadAll() {
    if (loading) return loading;
    loading = Promise.all(neededFiles().map(function (item) { return loadOne(item[0], item[1]); }));
    return loading;
  }

  function tint(img, color) {
    var canvas = document.createElement("canvas");
    canvas.width = img.width;
    canvas.height = img.height;
    var ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0);
    if (!color) return canvas;
    var data = ctx.getImageData(0, 0, canvas.width, canvas.height);
    var px = data.data;
    for (var i = 0; i < px.length; i += 4) {
      if (px[i + 3] === 0) continue;
      if (px[i] === 0 && px[i + 1] === 255 && px[i + 2] === 0) {
        px[i + 3] = 0;
        continue;
      }
      px[i] = Math.round(px[i] * color.r / 255);
      px[i + 1] = Math.round(px[i + 1] * color.g / 255);
      px[i + 2] = Math.round(px[i + 2] * color.b / 255);
    }
    ctx.putImageData(data, 0, 0);
    return canvas;
  }

  function drawSprite(ctx, img, part, colors, origin, zoom) {
    var a = POINTS[part.p1];
    var b = POINTS[part.p2];
    var r = Math.atan2(b[1] - a[1], b[0] - a[0]);
    var c = Math.cos(r);
    var s = Math.sin(r);
    var w = img.width / SCALE;
    var h = img.height / SCALE;
    var cx = part.cx * w;
    var cy = part.cy * h;
    var sx = 1;
    var sy = 1;
    if (part.flex) {
      var dist = Math.sqrt((b[0] - a[0]) * (b[0] - a[0]) + (b[1] - a[1]) * (b[1] - a[1]));
      sx = Math.min(1.5, dist / part.flex);
    }
    var color = part.color && part.color !== "none" ? colors[part.color] : null;
    var sprite = tint(img, color);
    ctx.save();
    ctx.translate(origin.x, origin.y);
    ctx.scale(zoom, zoom);
    ctx.transform(c * sx, s * sx, -s * sy, c * sy, a[0], a[1] + 1);
    ctx.drawImage(sprite, -cx, -cy, w, h);
    ctx.restore();
  }

  function hairParts(style) {
    if (style === 1) {
      return [
        { file: "hair1.png", p1: 9, p2: 12, cx: 0, cy: 0.5, color: "hair" },
        { file: "dred.png", p1: 23, p2: 24, cx: 0, cy: 1.22, color: "hair", dread: 0 },
        { file: "dred.png", p1: 23, p2: 24, cx: 0.1, cy: 0.5, color: "hair", dread: 1 },
        { file: "dred.png", p1: 23, p2: 24, cx: 0.04, cy: -0.3, color: "hair", dread: 2 },
        { file: "dred.png", p1: 23, p2: 24, cx: 0, cy: -0.9, color: "hair", dread: 3 },
        { file: "dred.png", p1: 23, p2: 24, cx: -0.2, cy: -1.35, color: "hair", dread: 4 }
      ];
    }
    if (style === 2) return [{ file: "hair2.png", p1: 9, p2: 12, cx: 0, cy: 0.5, color: "hair" }];
    if (style === 3) return [{ file: "hair3.png", p1: 9, p2: 12, cx: 0, cy: 0.5, color: "hair" }];
    if (style === 4) return [{ file: "hair4.png", p1: 9, p2: 12, cx: 0, cy: 0.5, color: "hair" }];
    return [];
  }

  function headValue(value) {
    var n = Number(value);
    if (n === 34) return 1;
    if (n === 124) return 2;
    return n;
  }

  function draw(canvas, player) {
    var ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#1c2430";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    var colors = {
      shirt: parseColor(player.Main_Color),
      pants: parseColor(player.Pants_Color),
      skin: parseColor(player.Skin_Color),
      hair: parseColor(player.Hair_Color),
      jet: parseColor(player.Jet_Color)
    };
    var zoom = Math.max(3.2, Math.min(11, (canvas.height - 40) / 20));
    var origin = { x: canvas.width / 2 + 4, y: canvas.height - 28 };
    var hair = Number(player.Hair_Style) || 0;
    var head = headValue(player.Head_Style);
    var chain = Number(player.Chain_Style) || 0;
    var sec = Math.max(0, Math.min(5, Number(player.Sec_Weapon) || 0));

    function img(folder, name) { return images[folder + "/" + name]; }

    var gun = SECONDARY[sec];
    drawSprite(ctx, img("weapons-gfx", gun.file), { p1: 5, p2: 10, cx: gun.cx, cy: gun.cy, color: "none" }, colors, origin, zoom);

    BODY.forEach(function (part) {
      drawSprite(ctx, img("gostek-gfx", part.file), part, colors, origin, zoom);
    });

    var showHair = head === 0 || hair === 3;
    if (showHair) {
      hairParts(hair).forEach(function (part) {
        if (!part.dread && part.dread !== 0) {
          drawSprite(ctx, img("gostek-gfx", part.file), part, colors, origin, zoom);
          return;
        }
        var headA = POINTS[9];
        var headB = POINTS[12];
        var hr = Math.atan2(headB[1] - headA[1], headB[0] - headA[0]) - Math.PI / 2;
        var dred = img("gostek-gfx", "dred.png");
        var w = dred.width / SCALE;
        var h = dred.height / SCALE;
        var localX = -part.cy * h;
        var localY = part.cx * w;
        var rx = localX * Math.cos(hr) - localY * Math.sin(hr);
        var ry = localX * Math.sin(hr) + localY * Math.cos(hr);
        var sx = 0.75 + 0.05 * part.dread;
        ctx.save();
        ctx.translate(origin.x, origin.y);
        ctx.scale(zoom, zoom);
        ctx.transform(sx, 0, 0, 1, POINTS[23][0] + rx, POINTS[23][1] + ry + 1);
        ctx.drawImage(tint(dred, colors.hair), 0, -0.5 * h, w, h);
        ctx.restore();
      });
    }

    if (head === 1) drawSprite(ctx, img("gostek-gfx", "helm.png"), { p1: 9, p2: 12, cx: 0, cy: 0.5, color: "shirt" }, colors, origin, zoom);
    if (head === 2) drawSprite(ctx, img("gostek-gfx", "kap.png"), { p1: 9, p2: 12, cx: 0, cy: 0.5, color: "shirt" }, colors, origin, zoom);

    if (chain === 1 || chain === 2) {
      var chainFile = chain === 1 ? "lancuch.png" : "zlotylancuch.png";
      var pendant = chain === 1 ? "metal.png" : "zloto.png";
      drawSprite(ctx, img("gostek-gfx", chainFile), { p1: 10, p2: 22, cx: 0.1, cy: 0.5, color: "none" }, colors, origin, zoom);
      drawSprite(ctx, img("gostek-gfx", chainFile), { p1: 11, p2: 22, cx: 0.1, cy: 0.5, color: "none" }, colors, origin, zoom);
      drawSprite(ctx, img("gostek-gfx", pendant), { p1: 22, p2: 21, cx: 0.5, cy: chain === 1 ? 0.7 : 0.5, color: "none" }, colors, origin, zoom);
    }

    ctx.fillStyle = colors.jet.hex;
    ctx.fillRect(12, canvas.height - 22, 18, 10);
    ctx.fillStyle = "#fff";
    ctx.font = "11px Tahoma, sans-serif";
    ctx.fillText(player.Name || "Major", 10, 16);
    ctx.fillText("Jet", 34, canvas.height - 13);
  }

  root.SoldatGostekPreview = {
    parseColor: parseColor,
    toSoldatColor: toSoldatColor,
    loadAll: loadAll,
    draw: draw
  };
})(typeof window !== "undefined" ? window : global);

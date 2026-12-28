(function (root) {
  "use strict";

  var CONTROL_BINDS = [
    { ini: "Left", command: "+left", label: "Left" },
    { ini: "Right", command: "+right", label: "Right" },
    { ini: "Jump", command: "+jump", label: "Jump" },
    { ini: "Crouch", command: "+crouch", label: "Crouch" },
    { ini: "Prone", command: "+prone", label: "Prone" },
    { ini: "Fire", command: "+fire", label: "Fire" },
    { ini: "Fly", command: "+jet", label: "Jet" },
    { ini: "Change", command: "+changeweapon", label: "Change weapon" },
    { ini: "Reload", command: "+reload", label: "Reload" },
    { ini: "Drop", command: "+dropweapon", label: "Drop weapon" },
    { ini: "Grenade", command: "+throwgrenade", label: "Grenade" },
    { ini: "Chat", command: "+chat", label: "Chat" },
    { ini: "TeamChat", command: "+teamchat", label: "Team chat" },
    { ini: "Radio", command: "+radio", label: "Radio" },
    { ini: "Weapons", command: "+weapons", label: "Weapons menu" }
  ];

  var WIN_KEYS = {
    Left: "30", Right: "32", Jump: "17", Crouch: "31", Fire: "mb0", Fly: "mb1",
    Grenade: "18", Change: "16", Drop: "33", Reload: "19", Chat: "20", Prone: "45",
    TeamChat: "21", Weapons: "15", Radio: "47", Flagthrow: "jc"
  };

  var KEY_TO_WIN = {
    A: "30", D: "32", W: "17", S: "31", X: "45", Q: "16", R: "19", F: "33",
    E: "18", T: "20", Y: "21", V: "47", TAB: "15",
    MOUSE1: "mb0", MOUSE3: "mb1", MOUSE2: "mb2"
  };

  function pathsFromResources(resourcesPath) {
    var base = resourcesPath.replace(/\/$/, "") + "/Soldat Client.app/Contents";
    return {
      clientCfg: base + "/Resources/configs/client.cfg",
      soldatIni: base + "/MacOS/soldat.ini",
      mapsResources: base + "/Resources/mapslist.txt",
      mapsServer: base + "/MacOS/mapslist.txt"
    };
  }

  function readText(fs, file, fallback) {
    try {
      return fs.readFileSync(file, "utf8");
    } catch (err) {
      if (fallback != null) return fallback;
      throw err;
    }
  }

  function parseIni(text) {
    var sections = {};
    var order = [];
    var current = "";
    sections[""] = {};
    String(text || "").split(/\r?\n/).forEach(function (line) {
      var trimmed = line.trim();
      if (!trimmed || trimmed.charAt(0) === ";" || trimmed.charAt(0) === "#") return;
      var sec = trimmed.match(/^\[(.+)\]$/);
      if (sec) {
        current = sec[1];
        if (!sections[current]) {
          sections[current] = {};
          order.push(current);
        }
        return;
      }
      var eq = trimmed.indexOf("=");
      if (eq < 0) return;
      sections[current][trimmed.slice(0, eq)] = trimmed.slice(eq + 1);
    });
    return { sections: sections, order: order, raw: text };
  }

  function iniGet(ini, section, key, fallback) {
    var block = ini.sections[section] || {};
    return Object.prototype.hasOwnProperty.call(block, key) ? block[key] : fallback;
  }

  function setIniValue(text, section, key, value) {
    var lines = String(text || "").split(/\r?\n/);
    var inSection = false;
    var foundSection = false;
    var replaced = false;
    var out = [];
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      var trimmed = line.trim();
      var sec = trimmed.match(/^\[(.+)\]$/);
      if (sec) {
        if (inSection && !replaced) {
          out.push(key + "=" + value);
          replaced = true;
        }
        inSection = sec[1] === section;
        if (inSection) foundSection = true;
        out.push(line);
        continue;
      }
      if (inSection && trimmed.indexOf(key + "=") === 0) {
        out.push(key + "=" + value);
        replaced = true;
        continue;
      }
      out.push(line);
    }
    if (inSection && !replaced) {
      out.push(key + "=" + value);
      replaced = true;
    }
    if (!foundSection) {
      if (out.length && out[out.length - 1] !== "") out.push("");
      out.push("[" + section + "]");
      out.push(key + "=" + value);
    }
    return out.join("\n").replace(/\n*$/, "\n");
  }

  function cvarGet(text, name, fallback) {
    var re = new RegExp("(?:^|\\n)\\s*" + name + "\\s+(\"[^\"]*\"|\\S+)", "i");
    var m = String(text || "").match(re);
    if (!m) return fallback;
    var raw = m[1];
    if (raw.charAt(0) === "\"") raw = raw.slice(1, -1);
    return raw;
  }

  function cvarSet(text, name, value, quote) {
    var rendered = quote ? name + " \"" + String(value).replace(/"/g, "") + "\"" : name + " " + value;
    var re = new RegExp("(^|\\n)([ \\t]*)" + name + "[ \\t]+(\"[^\"]*\"|\\S+)", "i");
    if (re.test(text)) return text.replace(re, "$1$2" + rendered);
    return String(text || "").replace(/\s*$/, "\n") + rendered + "\n";
  }

  function bindGet(text, command, fallback) {
    var re = new RegExp("(?:^|\\n)\\s*bind\\s+\"([^\"]+)\"\\s+\"" + command.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\"", "i");
    var m = String(text || "").match(re);
    return m ? m[1] : fallback;
  }

  function bindSet(text, command, key) {
    var safeKey = String(key || "").replace(/"/g, "");
    var re = new RegExp("(^|\\n)([ \\t]*)bind\\s+\"[^\"]+\"\\s+\"" + command.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\"", "i");
    var line = "bind \"" + safeKey + "\" \"" + command + "\"";
    if (re.test(text)) return text.replace(re, "$1$2" + line);
    return String(text || "").replace(/\s*$/, "\n") + line + "\n";
  }

  function normalizeMaps(text) {
    return String(text || "")
      .replace(/^\uFEFF/, "")
      .split(/\r?\n/)
      .map(function (line) { return line.trim(); })
      .filter(Boolean)
      .join("\r\n") + "\r\n";
  }

  function load(fs, resourcesPath) {
    var p = pathsFromResources(resourcesPath);
    var cfg = readText(fs, p.clientCfg, "");
    var iniText = readText(fs, p.soldatIni, "");
    var ini = parseIni(iniText);
    var maps = readText(fs, p.mapsServer, readText(fs, p.mapsResources, ""));
    var controls = {};
    CONTROL_BINDS.forEach(function (item) {
      controls[item.ini] = bindGet(cfg, item.command, "");
    });
    return {
      paths: p,
      player: {
        Name: cvarGet(cfg, "cl_player_name", iniGet(ini, "PLAYER", "Name", "Major")),
        Skin_Color: cvarGet(cfg, "cl_player_skin", iniGet(ini, "PLAYER", "Skin_Color", "$008F8F8F")),
        Main_Color: cvarGet(cfg, "cl_player_shirt", iniGet(ini, "PLAYER", "Main_Color", "$008F8F8F")),
        Pants_Color: cvarGet(cfg, "cl_player_pants", iniGet(ini, "PLAYER", "Pants_Color", "$008F8F8F")),
        Hair_Color: cvarGet(cfg, "cl_player_hair", iniGet(ini, "PLAYER", "Hair_Color", "$00000000")),
        Jet_Color: cvarGet(cfg, "cl_player_jet", iniGet(ini, "PLAYER", "Jet_Color", "$008F8F8F")),
        Hair_Style: cvarGet(cfg, "cl_player_hairstyle", iniGet(ini, "PLAYER", "Hair_Style", "1")),
        Head_Style: cvarGet(cfg, "cl_player_headstyle", iniGet(ini, "PLAYER", "Head_Style", "1")),
        Chain_Style: cvarGet(cfg, "cl_player_chainstyle", iniGet(ini, "PLAYER", "Chain_Style", "1")),
        Sec_Weapon: cvarGet(cfg, "cl_player_secwep", iniGet(ini, "PLAYER", "Sec_Weapon", "1"))
      },
      graphics: {
        Fullscreen: cvarGet(cfg, "r_fullscreen", iniGet(ini, "GRAPHICS", "Fullscreen", "0")),
        Screen_Width: cvarGet(cfg, "r_screenwidth", iniGet(ini, "GRAPHICS", "Screen_Width", "1600")),
        Screen_Height: cvarGet(cfg, "r_screenheight", iniGet(ini, "GRAPHICS", "Screen_Height", "900")),
        Scale_Interface: cvarGet(cfg, "r_scaleinterface", iniGet(ini, "GRAPHICS", "Scale_Interface", "1")),
        Weather: cvarGet(cfg, "r_weathereffects", iniGet(ini, "GRAPHICS", "Weather", "0")),
        Swap_Effect: cvarGet(cfg, "r_swapeffect", "0"),
        Max_Framerate: cvarGet(cfg, "r_maxfps", iniGet(ini, "GRAPHICS", "Max_Framerate", "4000")),
        Fps_Limit: cvarGet(cfg, "r_fpslimit", "0"),
        Texture_Filter: cvarGet(cfg, "r_texturefilter", iniGet(ini, "GRAPHICS", "Texture_Filter", "2")),
        Mipmapping: cvarGet(cfg, "r_mipmapping", iniGet(ini, "GRAPHICS", "Mipmapping", "1")),
        Smooth_Edges: cvarGet(cfg, "r_smoothedges", iniGet(ini, "GRAPHICS", "Smooth_Edges", "1")),
        Enable_Animations: cvarGet(cfg, "r_animations", iniGet(ini, "GRAPHICS", "Enable_Animations", "1")),
        Render_Background: cvarGet(cfg, "r_renderbackground", iniGet(ini, "GRAPHICS", "Render_Background", "1")),
        Max_Particles: cvarGet(cfg, "r_maxsparks", iniGet(ini, "GRAPHICS", "Max_Particles", "557")),
        Compatibility: cvarGet(cfg, "r_compatibility", iniGet(ini, "GRAPHICS", "Compatibility", "0")),
        Dithering: cvarGet(cfg, "r_dithering", iniGet(ini, "GRAPHICS", "Dithering", "1")),
        Player_Indicator: cvarGet(cfg, "ui_playerindicator", iniGet(ini, "GRAPHICS", "Player_Indicator", "1")),
        Mouse_Sensitivity: iniGet(ini, "GAME", "Mouse_Sensitivity", "100")
      },
      sound: {
        Volume: cvarGet(cfg, "snd_volume", iniGet(ini, "SOUND", "Volume", "50")),
        Music_Volume: iniGet(ini, "SOUND", "Music_Volume", "50"),
        Play_Music: iniGet(ini, "GAME", "Play_Music", "0")
      },
      game: {
        GameStyle: iniGet(ini, "GAME", "GameStyle", "0"),
        Time_Limit: iniGet(ini, "GAME", "Time_Limit", "15"),
        Respawn_Time: iniGet(ini, "GAME", "Respawn_Time", "300"),
        Deathmatch_Limit: iniGet(ini, "GAME", "Deathmatch_Limit", "30"),
        Pointmatch_Limit: iniGet(ini, "GAME", "Pointmatch_Limit", "30"),
        Teammatch_Limit: iniGet(ini, "GAME", "Teammatch_Limit", "60"),
        Capture_Limit: iniGet(ini, "GAME", "Capture_Limit", "10"),
        Rambomatch_Limit: iniGet(ini, "GAME", "Rambomatch_Limit", "30"),
        Infiltration_Limit: iniGet(ini, "GAME", "Infiltration_Limit", "90"),
        Hold_Limit: iniGet(ini, "GAME", "Hold_Limit", "80"),
        Friendly_Fire: iniGet(ini, "GAME", "Friendly_Fire", "0"),
        Bonus_Frequency: iniGet(ini, "GAME", "Bonus_Frequency", "2"),
        Bonus_FlameGod: iniGet(ini, "GAME", "Bonus_FlameGod", "1"),
        Bonus_Predator: iniGet(ini, "GAME", "Bonus_Predator", "1"),
        Bonus_Berserker: iniGet(ini, "GAME", "Bonus_Berserker", "1"),
        Bonus_Vest: iniGet(ini, "GAME", "Bonus_Vest", "1"),
        Bonus_Cluster: iniGet(ini, "GAME", "Bonus_Cluster", "1"),
        Max_Grenades: iniGet(ini, "GAME", "Max_Grenades", "3"),
        Stationary_Guns: iniGet(ini, "GAME", "Stationary_Guns", "1"),
        Survival_Mode: iniGet(ini, "GAME", "Survival_Mode", "0"),
        Realistic_Mode: iniGet(ini, "GAME", "Realistic_Mode", "0"),
        Weapons_Mode: iniGet(ini, "GAME", "Weapons_Mode", "0"),
        Guns_Collide: iniGet(ini, "GAME", "Guns_Collide", "1"),
        Kits_Collide: iniGet(ini, "GAME", "Kits_Collide", "1"),
        Loop_Maps: iniGet(ini, "GAME", "Loop_Maps", "1"),
        Weapon_1: iniGet(ini, "GAME", "Weapon_1", "1"),
        Weapon_2: iniGet(ini, "GAME", "Weapon_2", "1"),
        Weapon_3: iniGet(ini, "GAME", "Weapon_3", "1"),
        Weapon_4: iniGet(ini, "GAME", "Weapon_4", "1"),
        Weapon_5: iniGet(ini, "GAME", "Weapon_5", "1"),
        Weapon_6: iniGet(ini, "GAME", "Weapon_6", "1"),
        Weapon_7: iniGet(ini, "GAME", "Weapon_7", "1"),
        Weapon_8: iniGet(ini, "GAME", "Weapon_8", "1"),
        Weapon_9: iniGet(ini, "GAME", "Weapon_9", "1"),
        Weapon_10: iniGet(ini, "GAME", "Weapon_10", "1"),
        Weapon_11: iniGet(ini, "GAME", "Weapon_11", "1"),
        Weapon_12: iniGet(ini, "GAME", "Weapon_12", "1"),
        Weapon_13: iniGet(ini, "GAME", "Weapon_13", "1"),
        Weapon_14: iniGet(ini, "GAME", "Weapon_14", "1")
      },
      network: {
        Server_Name: iniGet(ini, "NETWORK", "Server_Name", "Soldat Server"),
        Port: iniGet(ini, "NETWORK", "Port", "23040"),
        Max_Players: iniGet(ini, "NETWORK", "Max_Players", "8"),
        Game_Password: iniGet(ini, "NETWORK", "Game_Password", ""),
        Admin_Password: iniGet(ini, "NETWORK", "Admin_Password", ""),
        Connection: iniGet(ini, "NETWORK", "Connection", "LAN"),
        Lobby_Register: iniGet(ini, "NETWORK", "Lobby_Register", "0"),
        Balance_Teams: iniGet(ini, "NETWORK", "Balance_Teams", "1"),
        Max_Ping: iniGet(ini, "NETWORK", "Max_Ping", "1000"),
        Greeting_Message: iniGet(ini, "NETWORK", "Greeting_Message", ""),
        Internet_Connection: iniGet(ini, "NETWORK", "Internet_Connection", "3")
      },
      bots: {
        Difficulty: iniGet(ini, "BOTS", "Difficulty", "100"),
        Chat: iniGet(ini, "BOTS", "Chat", "1"),
        Random_Bots: iniGet(ini, "GAME", "Random_Bots", "0"),
        Random_Bots_1: iniGet(ini, "GAME", "Random_Bots_1", "0"),
        Random_Bots_2: iniGet(ini, "GAME", "Random_Bots_2", "0"),
        Random_Bots_3: iniGet(ini, "GAME", "Random_Bots_3", "0"),
        Random_Bots_4: iniGet(ini, "GAME", "Random_Bots_4", "0")
      },
      controls: controls,
      maps: String(maps || "").replace(/^\uFEFF/, "").replace(/\r\n/g, "\n").trim()
    };
  }

  function teamMode(style) {
    var n = String(style);
    return n === "1" || n === "2" || n === "3" || n === "5" || n === "6";
  }

  function fillTeamBots(data) {
    if (!data || !data.bots || !data.game) return data;
    if (!teamMode(data.game.GameStyle)) return data;
    var placed = ["Random_Bots_1", "Random_Bots_2", "Random_Bots_3", "Random_Bots_4"].reduce(function (sum, key) {
      return sum + (Number(data.bots[key]) || 0);
    }, 0);
    if (placed > 0) return data;
    var want = Number(data.bots.Random_Bots) || 0;
    if (want <= 0) return data;
    var max = Number(data.network && data.network.Max_Players) || 8;
    var total = Math.min(want, Math.max(0, max - 1));
    data.bots.Random_Bots_1 = String(Math.ceil(total / 2));
    data.bots.Random_Bots_2 = String(Math.floor(total / 2));
    data.bots.Random_Bots_3 = data.bots.Random_Bots_3 || "0";
    data.bots.Random_Bots_4 = data.bots.Random_Bots_4 || "0";
    return data;
  }

  function persistTeamBots(fs, resourcesPath, data) {
    var filled = fillTeamBots(JSON.parse(JSON.stringify(data)));
    var p = pathsFromResources(resourcesPath);
    var ini = readText(fs, p.soldatIni, "");
    ini = setIniValue(ini, "GAME", "Random_Bots", filled.bots.Random_Bots);
    ini = setIniValue(ini, "GAME", "Random_Bots_1", filled.bots.Random_Bots_1);
    ini = setIniValue(ini, "GAME", "Random_Bots_2", filled.bots.Random_Bots_2);
    ini = setIniValue(ini, "GAME", "Random_Bots_3", filled.bots.Random_Bots_3 || "0");
    ini = setIniValue(ini, "GAME", "Random_Bots_4", filled.bots.Random_Bots_4 || "0");
    fs.writeFileSync(p.soldatIni, ini);
    return filled;
  }

  function listBots(fs, resourcesPath) {
    var dir = pathsFromResources(resourcesPath).soldatIni.replace(/soldat\.ini$/, "bots");
    var names = [];
    try { names = fs.readdirSync(dir); } catch (err) { return []; }
    return names.filter(function (name) { return /\.bot$/i.test(name); }).map(function (name) {
      var text = readText(fs, dir + "/" + name, "");
      var bot = { file: name, Name: name.replace(/\.bot$/i, ""), Color1: "$008F8F8F", Color2: "$008F8F8F", Skin_Color: "$00BA7849", Hair_Color: "$00000000", Hair: "0", Headgear: "0", Chain: "0", Secondary_Weapon: "1" };
      String(text).split(/\r?\n/).forEach(function (line) {
        var eq = line.indexOf("=");
        if (eq < 0) return;
        var key = line.slice(0, eq);
        if (Object.prototype.hasOwnProperty.call(bot, key)) bot[key] = line.slice(eq + 1);
      });
      return bot;
    });
  }

  function save(fs, resourcesPath, data) {
    var p = pathsFromResources(resourcesPath);
    var cfg = readText(fs, p.clientCfg, "");
    var ini = readText(fs, p.soldatIni, "");
    data = fillTeamBots(JSON.parse(JSON.stringify(data)));

    cfg = cvarSet(cfg, "cl_player_name", data.player.Name, true);
    cfg = cvarSet(cfg, "cl_player_skin", data.player.Skin_Color, true);
    cfg = cvarSet(cfg, "cl_player_shirt", data.player.Main_Color, true);
    cfg = cvarSet(cfg, "cl_player_pants", data.player.Pants_Color, true);
    cfg = cvarSet(cfg, "cl_player_hair", data.player.Hair_Color, true);
    cfg = cvarSet(cfg, "cl_player_jet", data.player.Jet_Color, true);
    cfg = cvarSet(cfg, "cl_player_hairstyle", data.player.Hair_Style, true);
    cfg = cvarSet(cfg, "cl_player_headstyle", data.player.Head_Style, true);
    cfg = cvarSet(cfg, "cl_player_chainstyle", data.player.Chain_Style, true);
    cfg = cvarSet(cfg, "cl_player_secwep", data.player.Sec_Weapon, true);

    cfg = cvarSet(cfg, "r_fullscreen", data.graphics.Fullscreen, false);
    cfg = cvarSet(cfg, "r_screenwidth", data.graphics.Screen_Width, true);
    cfg = cvarSet(cfg, "r_screenheight", data.graphics.Screen_Height, true);
    cfg = cvarSet(cfg, "r_renderwidth", data.graphics.Screen_Width, true);
    cfg = cvarSet(cfg, "r_renderheight", data.graphics.Screen_Height, true);
    cfg = cvarSet(cfg, "r_scaleinterface", data.graphics.Scale_Interface, false);
    cfg = cvarSet(cfg, "r_weathereffects", data.graphics.Weather, true);
    cfg = cvarSet(cfg, "r_swapeffect", data.graphics.Swap_Effect, true);
    cfg = cvarSet(cfg, "r_maxfps", data.graphics.Max_Framerate, false);
    cfg = cvarSet(cfg, "r_fpslimit", data.graphics.Fps_Limit, false);
    cfg = cvarSet(cfg, "r_texturefilter", data.graphics.Texture_Filter, false);
    cfg = cvarSet(cfg, "r_mipmapping", data.graphics.Mipmapping, false);
    cfg = cvarSet(cfg, "r_smoothedges", data.graphics.Smooth_Edges, false);
    cfg = cvarSet(cfg, "r_animations", data.graphics.Enable_Animations, false);
    cfg = cvarSet(cfg, "r_renderbackground", data.graphics.Render_Background, false);
    cfg = cvarSet(cfg, "r_maxsparks", data.graphics.Max_Particles, false);
    cfg = cvarSet(cfg, "r_compatibility", data.graphics.Compatibility, false);
    cfg = cvarSet(cfg, "r_dithering", data.graphics.Dithering, false);
    cfg = cvarSet(cfg, "ui_playerindicator", data.graphics.Player_Indicator, false);
    var sens = Number(data.graphics.Mouse_Sensitivity);
    if (!isFinite(sens) || sens <= 0) sens = 100;
    cfg = cvarSet(cfg, "cl_sensitivity", String(sens / 100), false);
    cfg = cvarSet(cfg, "snd_volume", data.sound.Volume, false);

    CONTROL_BINDS.forEach(function (item) {
      if (data.controls[item.ini]) cfg = bindSet(cfg, item.command, data.controls[item.ini]);
    });

    ini = setIniValue(ini, "PLAYER", "Name", data.player.Name);
    ini = setIniValue(ini, "PLAYER", "Skin_Color", data.player.Skin_Color);
    ini = setIniValue(ini, "PLAYER", "Main_Color", data.player.Main_Color);
    ini = setIniValue(ini, "PLAYER", "Pants_Color", data.player.Pants_Color);
    ini = setIniValue(ini, "PLAYER", "Hair_Color", data.player.Hair_Color);
    ini = setIniValue(ini, "PLAYER", "Jet_Color", data.player.Jet_Color);
    ini = setIniValue(ini, "PLAYER", "Hair_Style", data.player.Hair_Style);
    ini = setIniValue(ini, "PLAYER", "Head_Style", data.player.Head_Style);
    ini = setIniValue(ini, "PLAYER", "Chain_Style", data.player.Chain_Style);
    ini = setIniValue(ini, "PLAYER", "Sec_Weapon", data.player.Sec_Weapon);

    ini = setIniValue(ini, "GAME", "Fullscreen", data.graphics.Fullscreen);
    ini = setIniValue(ini, "GAME", "Mouse_Sensitivity", data.graphics.Mouse_Sensitivity);
    ini = setIniValue(ini, "GAME", "Play_Music", data.sound.Play_Music);
    Object.keys(data.game).forEach(function (key) {
      ini = setIniValue(ini, "GAME", key, data.game[key]);
    });

    ini = setIniValue(ini, "GRAPHICS", "Screen_Width", data.graphics.Screen_Width);
    ini = setIniValue(ini, "GRAPHICS", "Screen_Height", data.graphics.Screen_Height);
    ini = setIniValue(ini, "GRAPHICS", "Render_Width", data.graphics.Screen_Width);
    ini = setIniValue(ini, "GRAPHICS", "Render_Height", data.graphics.Screen_Height);
    ini = setIniValue(ini, "GRAPHICS", "Scale_Interface", data.graphics.Scale_Interface);
    ini = setIniValue(ini, "GRAPHICS", "Weather", data.graphics.Weather);
    ini = setIniValue(ini, "GRAPHICS", "Swap_Effect", data.graphics.Swap_Effect);
    ini = setIniValue(ini, "GRAPHICS", "Max_Framerate", data.graphics.Max_Framerate);
    ini = setIniValue(ini, "GRAPHICS", "Fps_Limit", data.graphics.Fps_Limit);
    ini = setIniValue(ini, "GRAPHICS", "Texture_Filter", data.graphics.Texture_Filter);
    ini = setIniValue(ini, "GRAPHICS", "Mipmapping", data.graphics.Mipmapping);
    ini = setIniValue(ini, "GRAPHICS", "Smooth_Edges", data.graphics.Smooth_Edges);
    ini = setIniValue(ini, "GRAPHICS", "Enable_Animations", data.graphics.Enable_Animations);
    ini = setIniValue(ini, "GRAPHICS", "Render_Background", data.graphics.Render_Background);
    ini = setIniValue(ini, "GRAPHICS", "Max_Particles", data.graphics.Max_Particles);
    ini = setIniValue(ini, "GRAPHICS", "Compatibility", data.graphics.Compatibility);
    ini = setIniValue(ini, "GRAPHICS", "Dithering", data.graphics.Dithering);
    ini = setIniValue(ini, "GRAPHICS", "Player_Indicator", data.graphics.Player_Indicator);

    ini = setIniValue(ini, "SOUND", "Volume", data.sound.Volume);
    ini = setIniValue(ini, "SOUND", "Music_Volume", data.sound.Music_Volume);

    Object.keys(data.network).forEach(function (key) {
      ini = setIniValue(ini, "NETWORK", key, data.network[key]);
    });
    ini = setIniValue(ini, "NETWORK", "JoinPort", data.network.Port);

    ini = setIniValue(ini, "BOTS", "Difficulty", data.bots.Difficulty);
    ini = setIniValue(ini, "BOTS", "Chat", data.bots.Chat);
    ini = setIniValue(ini, "GAME", "Random_Bots", data.bots.Random_Bots);
    ini = setIniValue(ini, "GAME", "Random_Bots_1", data.bots.Random_Bots_1);
    ini = setIniValue(ini, "GAME", "Random_Bots_2", data.bots.Random_Bots_2);
    ini = setIniValue(ini, "GAME", "Random_Bots_3", data.bots.Random_Bots_3 || "0");
    ini = setIniValue(ini, "GAME", "Random_Bots_4", data.bots.Random_Bots_4 || "0");

    CONTROL_BINDS.forEach(function (item) {
      var key = String(data.controls[item.ini] || "").toUpperCase();
      ini = setIniValue(ini, "CONTROLS", item.ini, KEY_TO_WIN[key] || WIN_KEYS[item.ini]);
    });

    var maps = normalizeMaps(data.maps);
    fs.writeFileSync(p.clientCfg, cfg);
    fs.writeFileSync(p.soldatIni, ini);
    fs.writeFileSync(p.mapsResources, maps);
    fs.writeFileSync(p.mapsServer, maps);
    return load(fs, resourcesPath);
  }

  var api = {
    CONTROL_BINDS: CONTROL_BINDS,
    pathsFromResources: pathsFromResources,
    teamMode: teamMode,
    fillTeamBots: fillTeamBots,
    persistTeamBots: persistTeamBots,
    listBots: listBots,
    load: load,
    save: save
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SoldatConfig = api;
})(typeof window !== "undefined" ? window : global);

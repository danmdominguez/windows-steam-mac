using System;
using System.IO;
using System.Text.RegularExpressions;
using UndertaleModLib;
using UndertaleModLib.Compiler;
using UndertaleModLib.Decompiler;

EnsureDataLoaded();
var context = new GlobalDecompileContext(Data);
var group = new CodeImportGroup(Data);
string menu = "gml_GlobalScript_menu_workshop";
string http = "gml_Object_obj_platform_pump_Other_62";
string extension = "gml_GlobalScript_zs_discover";
if (Data.Code.ByName(extension) != null || Data.Code.ByName(menu) == null || Data.Code.ByName(http) == null)
    throw new ScriptException("Expected unmodified Workshop and HTTP handlers.");
var source = GetDecompiledText(Data.Code.ByName(menu), context).Replace("\r", "");
void Edit(string before, string after) {
    int i = source.IndexOf(before, StringComparison.Ordinal);
    if (i < 0 || i != source.LastIndexOf(before, StringComparison.Ordinal))
        throw new ScriptException("Workshop menu changed near " + before);
    source = source.Replace(before, after);
}
void Body(string name, string body) {
    var match = Regex.Match(source, @"(?ms)^function " + name + @"\([^\n]*\)\n\{\n(.*?)^\}");
    if (!match.Success) throw new ScriptException("Missing Workshop function " + name);
    Edit(match.Groups[1].Value, body + "\n");
}
Body("__menu_ws_send", "    zs_catalog_request(arg0, false);");
Body("__menu_ws_send_picks", "    zs_catalog_request(1, true);");
Edit("if (!is_numeric(arg0.preview) || arg0.preview == 0 || !platform_ugc_available())",
     "if (!is_string(arg0.preview) || arg0.preview == \"\")");
Edit("steam_ugc_download(arg0.preview, \"ws_cache/\" + arg0.key)",
     "http_get_file(arg0.preview, game_save_id + \"ws_cache/\" + arg0.key)");
Edit("var _a = http_get_file", "directory_create(game_save_id + \"ws_cache\");\n    var _a = http_get_file");
Edit("if (_a > 0)\n    {\n        variable_struct_set(_ws.preview_req", "if (_a >= 0)\n    {\n        variable_struct_set(_ws.preview_req");
Edit("if (!is_numeric(arg0.preview) || arg0.preview == 0)", "if (!is_string(arg0.preview) || arg0.preview == \"\")");
Edit("return language_get_string(\"ui.ws_btn_subscribe\");",
     "return zs_install_label(_it);");
Edit("var _labels = [language_get_string(\"ui.ws_btn_subscribing\")",
     "var _labels = [\"Downloading\", language_get_string(\"ui.ws_btn_subscribing\")");
Edit("switch (menu_ws_local(_it))\n    {\n        case \"subscribing\":\n            return language_get_string(\"ui.ws_note_sub_asking\");",
     "var _notice = zs_install_note(_it); if (_notice != \"\") return _notice;\n    switch (menu_ws_local(_it))\n    {\n        case \"subscribing\":\n            return language_get_string(\"ui.ws_note_sub_asking\");");
var subscribe = Regex.Match(source, @"(?ms)^    var _a = steam_ugc_subscribe_item.*?^    return ""subscribe"";");
if (!subscribe.Success) throw new ScriptException("Missing Workshop subscribe action");
Edit(subscribe.Value, "    zs_install_start(_it.key);\n    return \"\";");
Edit("var _votes = arg0.up + arg0.down;\n    if (_votes < 5)\n    {\n        return -1;",
     "if (variable_struct_exists(arg0, \"stars\")) return arg0.stars;\n    var _votes = arg0.up + arg0.down;\n    if (_votes < 5)\n    {\n        return -1;");
Edit("var _votes = arg0.up + arg0.down;\n    if (_votes < 5)\n    {\n        return language_get_string",
     "var _votes = variable_struct_exists(arg0, \"vote_count\") ? arg0.vote_count : arg0.up + arg0.down;\n    if (_votes < 5)\n    {\n        return language_get_string");
Edit("if (!platform_ugc_available())\n    {\n        return false;\n    }\n    var _st = menu_ws_local(_it);", "var _st = menu_ws_local(_it);");
Edit("@@array_get@@(string_split(_tag_text, \",\", true), 0)", "array_first(string_split(_tag_text, \",\", true))");
source = source.Replace("@@array_get@@(_keys, _i)", "_keys[_i]");
Edit("var _st = menu_ws_local(_it);\n    return _st == \"\" ||",
     "var _st = menu_ws_local(_it);\n    return (_st == \"\" && zs_install_allowed(_it)) ||");
Edit("if (variable_struct_exists(_ws.subs, arg0.key))",
     "if (zs_install_ready(arg0.key)) return \"ready\";\n    if (variable_struct_exists(_ws.subs, arg0.key))");
string mods = "gml_GlobalScript_menu_mods";
string step = "function menu_mods_leave_step()\n{";
var page = GetDecompiledText(Data.Code.ByName(mods), context).Replace("\r", "");
if (!page.Contains(step)) throw new ScriptException("Missing Mods page step");
group.QueueReplace(mods, page.Replace(step, step + "\n    zs_install_tick();"));
// Mod speakers (including Expert Armorsmith) can outnumber the NPC's repair lines.
string repair = "gml_GlobalScript_npc_dialogue_get_repair";
var lookup = Data.Code.ByName(repair);
if (lookup == null) throw new ScriptException("Missing NPC repair dialogue lookup.");
var repairSource = GetDecompiledText(lookup, context).Replace("\r", "");
const string firstRead = "    var _text = arg0.text_repair[speaker_get_index(arg0.npc_speaker_id)];";
int readAt = repairSource.IndexOf(firstRead, StringComparison.Ordinal);
if (readAt < 0 || readAt != repairSource.LastIndexOf(firstRead, StringComparison.Ordinal) ||
    repairSource.Substring(0, readAt).Contains("arg0.text_repair"))
    throw new ScriptException("NPC repair dialogue lookup changed. Review the speaker fallback.");
var fallback = @"    var _speaker = speaker_get_index(arg0.npc_speaker_id);
    if (_speaker < 0 || _speaker >= array_length(arg0.text_repair))
        return language_get_string(""npc.interaction.repair_armor"");
";
group.QueueReplace(repair, repairSource.Replace(firstRead, fallback + firstRead));
var dir = Path.GetDirectoryName(ScriptPath);
group.QueueReplace(extension, File.ReadAllText(Path.Combine(dir, "discover.gml")));
group.QueueReplace(menu, source);
group.QueuePrepend(http, "zs_catalog_http(async_load);\n");
group.Import();
Console.WriteLine("Discover installed");

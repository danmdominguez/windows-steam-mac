function zs_catalog_escape(_text) {
    var _buf = buffer_create(string_byte_length(_text) + 1, buffer_fixed, 1);
    buffer_write(_buf, buffer_text, _text);
    var _out = "";
    var _hex = "0123456789ABCDEF";
    for (var _i = 0; _i < buffer_tell(_buf); ++_i) {
        var _v = buffer_peek(_buf, _i, buffer_u8);
        _out += "%" + string_char_at(_hex, 1 + (_v div 16)) + string_char_at(_hex, 1 + (_v mod 16));
    }
    buffer_delete(_buf);
    return _out;
}

function zs_catalog_request(_page, _picks) {
    var _ws = menu_ws();
    _ws.state = "loading";
    if (_picks) {
        var _list = menu_ws_picks_list();
        var _body = "itemcount=" + string(array_length(_list));
        for (var _i = 0; _i < array_length(_list); ++_i)
            _body += "&publishedfileids[" + string(_i) + "]=" + _list[_i].id;
        _ws.query_id = http_post_string("https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/", _body);
    } else {
        var _url = "https://steamcommunity.com/workshop/browse/?appid=1782120&section=readytouseitems&days=7&p=" + string(_page);
        _url += "&browsesort=" + (_ws.search == "" ? _ws.sort : "textsearch");
        if (_ws.search != "") _url += "&searchtext=" + zs_catalog_escape(_ws.search);
        if (menu_ws_tag() != "") _url += "&requiredtags%5B%5D=" + zs_catalog_escape(menu_ws_tag());
        _ws.query_id = http_get(_url);
    }
    if (_ws.query_id < 0) _ws.state = "error";
}

function zs_catalog_page(_html, _page) {
    var _start = string_pos("id=\"valve-ssr-data\"", _html);
    if (_start == 0) throw "Missing Workshop data";
    var _tail = string_delete(_html, 1, _start);
    _tail = string_delete(_tail, 1, string_pos(">", _tail));
    var _root = json_parse(string_copy(_tail, 1, string_pos("</script>", _tail) - 1));
    var _queries = json_parse(_root.renderContext.queryData).queries;
    for (var _i = 0; _i < array_length(_queries); ++_i) {
        var _q = _queries[_i];
        if (_q.queryKey[0] == "workshop_browse" && _q.state.data.current_page == _page)
            return _q.state.data;
    }
    throw "No matching Workshop page";
}

function zs_catalog_item(_row, _picks) {
    var _app = _picks ? _row.consumer_app_id : _row.consumer_appid;
    if (_app != 1782120 || _row.banned || string_digits(_row.publishedfileid) != _row.publishedfileid) return undefined;
    var _map = ds_map_create();
    ds_map_set(_map, "published_file_id", int64(_row.publishedfileid));
    ds_map_set(_map, "title", _row.title);
    ds_map_set(_map, "description", _picks ? _row.description : _row.short_description);
    ds_map_set(_map, "file_size", real(_row.file_size));
    ds_map_set(_map, "time_updated", _row.time_updated);
    ds_map_set(_map, "time_created", _row.time_created);
    var _tags = [];
    if (variable_struct_exists(_row, "tags"))
        for (var _i = 0; _i < array_length(_row.tags); ++_i) array_push(_tags, _row.tags[_i].tag);
    ds_map_set(_map, "tags", _tags);
    if (variable_struct_exists(_row, "preview_url") && string_pos("https://images.steamusercontent.com/", _row.preview_url) == 1)
        ds_map_set(_map, "handle_preview_file", _row.preview_url + "?imw=400&imh=300&ima=fit");
    var _item = __menu_ws_item(_map);
    ds_map_destroy(_map);
    if (!_picks) {
        _item.stars = _row.star_rating;
        _item.vote_count = _row.total_votes;
    }
    return _item;
}

function zs_catalog_http(_event) {
    if (!variable_global_exists("menu_ws_data") || !is_struct(global.menu_ws_data)) return;
    var _ws = menu_ws();
    var _id = ds_map_find_value(_event, "id");
    var _status = ds_map_find_value(_event, "status");
    if (_status > 0) return;
    var _key = string(_id);
    if (variable_struct_exists(_ws.preview_req, _key)) {
        var _mod = variable_struct_get(_ws.preview_req, _key);
        variable_struct_remove(_ws.preview_req, _key);
        __menu_ws_preview_loaded(_mod, _status == 0);
        return;
    }
    if (_id != _ws.query_id || _ws.state != "loading") return;
    _ws.query_id = -1;
    try {
        if (_status != 0) throw "Workshop HTTP request failed";
        var _body = ds_map_find_value(_event, "result");
        var _picks = _ws.mode == "picks";
        var _rows;
        var _total;
        var _last = _picks;
        if (_picks) {
            _rows = json_parse(_body).response.publishedfiledetails;
            _total = array_length(_rows);
        } else {
            var _page = zs_catalog_page(_body, _ws.loaded_pages + 1);
            _rows = _page.results;
            _total = _page.total_count;
            _last = _page.current_page >= _page.total_pages;
        }
        var _items = [];
        for (var _i = 0; _i < array_length(_rows); ++_i) {
            var _row = _rows[_i];
            if (_picks && _row.result != 1) continue;
            var _item = zs_catalog_item(_row, _picks);
            if (!is_struct(_item)) continue;
            if (_picks) {
                var _list = menu_ws_picks_list();
                var _pick = _list[_i];
                _item.why = _pick.why_key == "" ? _pick.why : language_get_string(_pick.why_key);
                _item.desc_lines = array_concat(menu_mods_wrap(_item.why, "font_munro_24", 488, 4), _item.desc_lines);
            }
            array_push(_items, _item);
        }
        for (var _j = 0; _j < array_length(_items); ++_j) array_push(_ws.items, _items[_j]);
        _ws.loaded_pages += 1;
        _ws.total = (_last || array_length(_rows) == 0) ? array_length(_ws.items) : _total;
        _ws.state = "ok";
        __menu_ws_more();
    } catch (_err) {
        show_debug_message("Discover: " + string(_err));
        _ws.state = "error";
    }
}

function zs_install_state() {
    static _state = { key: "", token: "", phase: "", note: "", next: -1, sent: 0, pulse: -1, ready: {} };
    return _state;
}

function zs_install_write(_name, _text) {
    var _buf = buffer_create(string_byte_length(_text), buffer_fixed, 1);
    buffer_write(_buf, buffer_text, _text);
    buffer_save(_buf, game_save_id + _name);
    buffer_delete(_buf);
}

function zs_install_busy() {
    var _phase = zs_install_state().phase;
    return _phase == "starting" || _phase == "busy";
}

function zs_install_tick() {
    var _s = zs_install_state();
    if (current_time < _s.next) return;
    _s.next = current_time + 250;
    if (current_time >= _s.pulse) {
        zs_install_write("zs_menu.txt", string(current_time));
        _s.pulse = current_time + 750;
    }
    if (!zs_install_busy()) return;
    var _path = game_save_id + "zs_status.json";
    if (file_exists(_path)) {
        var _buf = buffer_load(_path);
        if (_buf >= 0) {
            var _text = buffer_read(_buf, buffer_text);
            buffer_delete(_buf);
            try {
                var _r = json_parse(_text);
                if (_r.token == _s.token && _r.item == _s.key) {
                    _s.phase = _r.phase;
                    _s.note = _r.note;
                    if (_s.phase == "ready") {
                        variable_struct_set(_s.ready, _s.key, true);
                        global.Mods_Is_Dirty = true;
                        menu_ws().local_time = -100000;
                    }
                }
            } catch (_err) { }
        }
    }
    if (zs_install_busy() && current_time - _s.sent > (_s.phase == "starting" ? 15000 : 640000)) {
        _s.phase = "error";
        _s.note = "Installer timed out. Please retry.";
    }
}

function zs_install_ready(_key) {
    var _s = zs_install_state();
    return variable_struct_exists(_s.ready, _key);
}

function zs_install_allowed(_it) {
    return !zs_install_busy() && _it.key != "3825131148";
}

function zs_install_label(_it) {
    var _s = zs_install_state();
    if (!is_struct(_it)) return "Install";
    if (_it.key == "3825131148") return "ZS+ active";
    if (_it.key == _s.key) {
        if (zs_install_busy()) return "Installing";
        if (_s.phase == "error") return "Retry";
    }
    return "Install";
}

function zs_install_note(_it) {
    var _s = zs_install_state();
    if (_it.key == _s.key && _s.phase != "ready") return _s.note;
    if (zs_install_busy()) return "Another install is in progress.";
    if (_it.key == "3825131148") return "Update ZS+ with the game closed.";
    return "";
}

function zs_install_start(_key) {
    var _s = zs_install_state();
    _s.key = _key;
    _s.sent = current_time;
    _s.token = string(current_time) + "-" + string(get_timer());
    _s.phase = "starting";
    _s.note = "Starting installer...";
    zs_install_write("zs_request.json", json_stringify({ token: _s.token, item: _key }));
}

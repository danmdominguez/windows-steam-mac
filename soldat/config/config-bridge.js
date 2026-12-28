(function () {
  var mounted = { settings: false, local: false, multi: false };

  function ensurePanel(id) {
    var panel = document.getElementById(id);
    if (panel) return panel;
    panel = document.createElement("div");
    panel.id = id;
    panel.style.cssText = "display:none;position:fixed;left:0;right:0;top:64px;bottom:0;z-index:20;background:#d4d0c8;overflow:hidden;";
    document.body.appendChild(panel);
    return panel;
  }

  function readEditorFile(name) {
    var fs = require("fs");
    var path = require("path");
    var tries = [
      path.join(process.resourcesPath, name),
      path.join(process.resourcesPath, "app.asar", name),
      path.join(__dirname, name)
    ];
    var last = null;
    for (var i = 0; i < tries.length; i++) {
      try {
        return fs.readFileSync(tries[i], "utf8");
      } catch (err) {
        last = err;
      }
    }
    throw last || new Error("missing " + name);
  }

  function runScripts(container) {
    var scripts = Array.prototype.slice.call(container.querySelectorAll("script"));
    scripts.forEach(function (old) { old.parentNode.removeChild(old); });
    function next(i) {
      if (i >= scripts.length) return;
      var old = scripts[i];
      var script = document.createElement("script");
      script.async = false;
      if (old.src) {
        script.onload = function () { next(i + 1); };
        var fileName = String(old.src || "").split("/").pop();
        script.onerror = function () {
          try {
            script.remove();
            var inline = document.createElement("script");
            inline.textContent = readEditorFile(fileName);
            container.appendChild(inline);
            next(i + 1);
          } catch (err) {
            container.textContent = "Could not load menu: " + err;
          }
        };
        script.src = "app://./" + fileName;
        container.appendChild(script);
      } else {
        script.textContent = old.textContent;
        container.appendChild(script);
        next(i + 1);
      }
    }
    next(0);
  }

  function mountPage(panel, htmlName, key) {
    if (mounted[key]) return;
    mounted[key] = true;
    try {
      var html = readEditorFile(htmlName);
      var doc = new DOMParser().parseFromString(html, "text/html");
      var style = doc.querySelector("style");
      if (style) {
        var tag = document.createElement("style");
        tag.textContent = style.textContent;
        document.head.appendChild(tag);
      }
      panel.innerHTML = doc.body.innerHTML;
      runScripts(panel);
    } catch (err) {
      mounted[key] = false;
      panel.textContent = "Could not open menu: " + err;
    }
  }

  function route() {
    var hash = location.hash || "";
    if (hash.indexOf("/Settings") !== -1) return "settings";
    if (hash.indexOf("/local") !== -1) return "local";
    return "multi";
  }

  function sync() {
    var settings = ensurePanel("soldat-config-overlay");
    var local = ensurePanel("soldat-local-overlay");
    var multi = ensurePanel("soldat-multi-overlay");
    var current = route();
    settings.style.display = current === "settings" ? "block" : "none";
    local.style.display = current === "local" ? "block" : "none";
    multi.style.display = current === "multi" ? "block" : "none";
    if (current === "settings") mountPage(settings, "soldat-config.html", "settings");
    if (current === "local") mountPage(local, "soldat-local.html", "local");
    if (current === "multi") mountPage(multi, "soldat-multi.html", "multi");
  }

  window.addEventListener("hashchange", sync);
  window.addEventListener("load", sync);
  setInterval(sync, 400);
})();

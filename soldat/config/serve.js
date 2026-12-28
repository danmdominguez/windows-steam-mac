#!/usr/bin/env node
"use strict";

const http = require("http");
const fs = require("fs");
const path = require("path");
const { execFile } = require("child_process");

const root = __dirname;
const siblingHome = path.join(__dirname, "..");
const soldatHome = process.env.SOLDAT_HOME
  || (fs.existsSync(path.join(siblingHome, "soldatlauncher.app")) ? siblingHome : path.join(process.env.HOME || "", "Games", "Soldat"));
const resourcesPath = process.env.SOLDAT_RESOURCES || path.join(soldatHome, "soldatlauncher.app", "Contents", "Resources");
const core = require("./soldat-config-core.js");
const port = 8765;

function send(res, code, body, type) {
  res.writeHead(code, { "Content-Type": type || "text/plain; charset=utf-8" });
  res.end(body);
}

const server = http.createServer((req, res) => {
  if (req.url === "/api/config" && req.method === "GET") {
    try {
      send(res, 200, JSON.stringify(core.load(fs, resourcesPath)), "application/json");
    } catch (err) {
      send(res, 500, String(err.message || err));
    }
    return;
  }
  if (req.url === "/api/config" && req.method === "POST") {
    let raw = "";
    req.on("data", (chunk) => { raw += chunk; });
    req.on("end", () => {
      try {
        const saved = core.save(fs, resourcesPath, JSON.parse(raw));
        send(res, 200, JSON.stringify(saved), "application/json");
      } catch (err) {
        send(res, 500, String(err.message || err));
      }
    });
    return;
  }
  if (req.url.split("?")[0] === "/api/bots" && req.method === "GET") {
    try {
      send(res, 200, JSON.stringify(core.listBots(fs, resourcesPath)), "application/json");
    } catch (err) {
      send(res, 500, String(err.message || err));
    }
    return;
  }
  if (req.url.split("?")[0] === "/api/servers" && req.method === "GET") {
    http.get("http://api.soldat.pl/v0/servers?version=1.7.1", (up) => {
      let raw = "";
      up.on("data", (chunk) => { raw += chunk; });
      up.on("end", () => send(res, up.statusCode || 200, raw, "application/json"));
    }).on("error", (err) => send(res, 502, String(err.message || err)));
    return;
  }
  const mapMatch = req.url.split("?")[0].match(/^\/api\/map\/([A-Za-z0-9 _-]+)$/);
  if (mapMatch && req.method === "GET") {
    const mapsDir = path.join(resourcesPath, "Soldat Client.app", "Contents", "MacOS", "maps");
    const full = path.join(mapsDir, mapMatch[1] + ".pms");
    if (!full.startsWith(mapsDir) || !fs.existsSync(full)) {
      send(res, 404, "Not found");
      return;
    }
    send(res, 200, fs.readFileSync(full), "application/octet-stream");
    return;
  }
  const file = req.url === "/" ? "/soldat-config.html" : req.url.split("?")[0];
  const full = path.join(root, path.normalize(file).replace(/^(\.\.[/\\])+/, ""));
  if (!full.startsWith(root) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    send(res, 404, "Not found");
    return;
  }
  const ext = path.extname(full).toLowerCase();
  const type = ext === ".html" ? "text/html; charset=utf-8" : ext === ".png" ? "image/png" : "text/javascript; charset=utf-8";
  send(res, 200, fs.readFileSync(full), type);
});

server.listen(port, "127.0.0.1", () => {
  const url = "http://127.0.0.1:" + port + "/";
  console.log(url);
  if (process.argv.includes("--open")) execFile("open", [url], () => {});
});

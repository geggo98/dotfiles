{ pkgs, ... }:
{
  languages.javascript.enable = true;

  processes.web.exec = "node server.js";
  processes.worker.exec = "node worker.js";
}

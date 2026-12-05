{ inputs, ... }:
{
  flake.modules.homeManager.yt-dlp = { pkgs, lib, ... }:
    let
      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
      transcript = plusCli.fishFunction {
        cli = {
          name = "+yt-dlp-transcript";
          summary = "download subtitles and write a cleaned plain-text transcript";
          usage = [ "+yt-dlp-transcript [-q|--stdout] URL [SUB-LANGS]" ];
          description = [
            ("Downloads the subtitles (VTT) and writes a cleaned transcript into $TMPDIR/yt-dlp-transcript/ID.LANG.vtt and ID.LANG.txt. "
              + "It runs yt-dlp with --ignore-config, so the global `sub-langs = all` setting in ~/.config/yt-dlp/config does not force every language.")
            ("Without SUB-LANGS the original-language track is detected automatically: YouTube's machine translations carry a "
              + "`tlang=` parameter in their URL, the original does not. Uploader-provided subtitles win over auto-captions in "
              + "the same language. Only that one track is fetched, because pulling the translated tracks quickly triggers "
              + "HTTP 429 rate limits. Translate locally instead.")
          ];
          options = [
            { flags = [ "-q" "--stdout" ]; desc = "Pipe mode: print the transcripts to stdout, suppress info lines, send errors to stderr only."; }
          ];
          positionals = [
            { name = "URL"; desc = "The video URL."; }
            { name = "[SUB-LANGS]"; desc = "Subtitle languages to fetch, for example `de,en` or `en.*`."; }
          ];
          examples = [
            { cmd = "+yt-dlp-transcript URL de,en"; desc = "Fetch German and English."; }
            { cmd = "+yt-dlp-transcript -q URL | +wait-and-exec claude -p 'Summarize'"; }
          ];
          exit_codes = [
            { code = 1; desc = "No URL given, no subtitle track available, or the original track cannot be told apart (name one in SUB-LANGS)."; }
            { code = "N"; desc = "Otherwise the exit code of yt-dlp."; }
          ];
          see_also = [ "+wait-and-exec" "yt-dlp(1)" ];
        };
        body = builtins.readFile ./_files/shell/yt-dlp-transcript.fish;
      };
      # nixos-unstable supplies only the *build recipe* (runtime deps, patches,
      # completion/man-page generation) — kept current so it stays compatible
      # with bleeding-edge yt-dlp source.
      yt-dlp-pkgs = inputs.nixpkgs-yt-dlp.legacyPackages.${pkgs.stdenv.hostPlatform.system};

      # The *source* comes straight from yt-dlp upstream via the `yt-dlp-src`
      # flake input (pinned to a stable release tag in flake.nix). Whatever
      # version nixpkgs has packaged is irrelevant — bump the tag to upgrade.
      yt-dlp-src = inputs.yt-dlp-src;

      # Read the upstream version stamp so the store path and `yt-dlp --version`
      # report the real number (e.g. 2026.06.09) instead of nixpkgs' stale one.
      versionLine = lib.findFirst (l: lib.hasPrefix "__version__" l)
        "__version__ = '0-unstable'"
        (lib.splitString "\n" (builtins.readFile "${yt-dlp-src}/yt_dlp/version.py"));
      upstreamVersion = lib.elemAt (builtins.match "__version__ = '([^']+)'.*" versionLine) 0;

      latest-yt-dlp = yt-dlp-pkgs.yt-dlp.overridePythonAttrs (_old: {
        version = upstreamVersion;
        src = yt-dlp-src;
      });
    in
    {
      # ffmpeg is essential for yt-dlp: embed-thumbnail/embed-subs and
      # merging separate audio/video streams require it. The headless
      # variant ships all codecs/containers without the GUI libs.
      # aria2c (configured as downloader below) is enabled globally via
      # programs.aria2 in modules/packages.nix; if absent, yt-dlp falls
      # back to its built-in downloader — no hard dependency.
      home.packages = [ pkgs.ffmpeg-headless transcript.package ];

      programs.yt-dlp = {
        enable = true;
        package = latest-yt-dlp;
        settings = {
          embed-thumbnail = true;
          embed-subs = true;
          sub-langs = "all";
          downloader = "aria2c";
          downloader-args = "aria2c:'-c -x8 -s8 -k1M'";
        };
      };

      programs.fish = {
        shellAbbrs = {
          "+yt-dlp" = "yt-dlp -i --format 'bestvideo[ext=mp4]+bestaudio/best[ext=m4a]/best' --merge-output-format mp4 --no-post-overwrites --output ~/Downloads/yt-dlp/'%(title)s.%(ext)s'";
          "+yt-dlp-info" = ''yt-dlp --ignore-config --skip-download --no-playlist --print "Title:       %(title)s" --print "Uploader:    %(uploader)s" --print "Upload Date: %(upload_date)s" --print "Duration:    %(duration_string)s" --print "Views:       %(view_count)s" --print "URL:         %(webpage_url)s" --print "" --print "%(description)s"'';
        };
        functions = {
          "+yt-dlp-transcript" = transcript.function;
        };
      };
    };
}

{ ... }:
{
  # voxscriber — local speaker diarization (MLX Whisper + Pyannote).
  # https://pypi.org/project/voxscriber/
  #
  # mlx-whisper is not in nixpkgs, so we package its pure-Python wheel here
  # against nixpkgs' `mlx` core; voxscriber then pulls it in alongside the
  # already-packaged pyannote-audio/pydub/soundfile stack. Both wheels are
  # `py3-none-any`, so packaging is trivial — only the dependency closure
  # (torch/pyannote-audio/numba) is heavy. Apple-Silicon only (mlx), which
  # matches both hosts (aarch64-darwin); faster-whisper is excluded on this
  # platform by its env marker.
  flake.modules.homeManager.voxscriber = { pkgs, lib, ... }:
    let
      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
      cli = {
        name = "+transcribe-pipe";
        summary = "transcribe piped audio with voxscriber; Markdown to stdout";
        usage = [ "AUDIO-PRODUCER | +transcribe-pipe [VOXSCRIBER-OPTION…]" ];
        description = [
          ("Reads audio bytes from stdin, transcribes them with voxscriber and prints the Markdown transcript to stdout, "
            + "and nothing else. voxscriber needs a file path, so the function stages stdin to a seekable file in a "
            + "throwaway directory first.")
          ("Pipe the result through +wait-and-exec: transcription takes minutes and produces no output until the end, "
            + "and `claude -p` abandons stdin after a short grace period. A bare `… | claude -p …` often loses that race.")
          "Extra options go to voxscriber (--model, --speakers and so on). Do not pass --output or a second positional argument."
        ];
        examples = [
          { cmd = "curl -sL URL | +transcribe-pipe | +wait-and-exec claude -p 'Please summarize'"; }
        ];
        exit_codes = [
          { code = 2; desc = "Stdin is a terminal: there are no audio bytes to read."; }
          { code = "N"; desc = "Otherwise the result of the transcription."; }
        ];
        wraps = { command = "voxscriber"; help = [ "voxscriber" "--help" ]; };
        see_also = [ "+wait-and-exec" ];
      };
      transcribePipe = plusCli.fishFunction {
        inherit cli;
        body = builtins.readFile ./_files/shell/transcribe-pipe.fish;
      };
      # All deps must share one interpreter; python313Packages is the set that
      # ships mlx + pyannote-audio in nixpkgs 26.05.
      py = pkgs.python313Packages;

      mlx-whisper = py.buildPythonPackage rec {
        pname = "mlx-whisper";
        version = "0.4.3";
        format = "wheel";
        src = pkgs.fetchPypi {
          pname = "mlx_whisper"; # wheel dist name (underscored)
          inherit version format;
          dist = "py3";
          python = "py3";
          hash = "sha256-a4K2WXqZRkOj5Ulse8IppnLlyjCEWEVb/idudq4CRIk=";
        };
        dependencies = with py; [
          mlx
          numba
          numpy
          torch
          tqdm
          more-itertools
          tiktoken
          huggingface-hub
          scipy
        ];
        # mlx propagates the Python `ninja` package, whose setup-hook would
        # otherwise hijack build/install to run ninja — but this is a prebuilt
        # wheel with nothing to compile, and the ninja binary isn't on PATH.
        dontUseNinjaBuild = true;
        dontUseNinjaInstall = true;
        pythonImportsCheck = [ "mlx_whisper" ];
        doCheck = false;
      };

      voxscriber = py.buildPythonApplication rec {
        pname = "voxscriber";
        version = "0.2.8";
        format = "wheel";
        src = pkgs.fetchPypi {
          inherit pname version format;
          dist = "py3";
          python = "py3";
          hash = "sha256-7IQh0yaaG7M21A3DHkX3Xqea76XbkAz7cAP2Cdi7WG8=";
        };
        dependencies = [ mlx-whisper ] ++ (with py; [
          pyannote-audio
          pydub
          python-dotenv
          rich
          soundfile
          tqdm
        ]);
        # pydub shells out to ffmpeg/ffprobe at runtime, and voxscriber-doctor
        # checks for them — inject ffmpeg onto the wrapped scripts' PATH.
        # One list element per word: nixpkgs 26.11 passes the array elements to
        # makeWrapper unsplit, so a single "--prefix PATH : ..." string fails with
        # "makeWrapper doesn't understand the arg" (measured 2026-12-05).
        makeWrapperArgs = [
          "--prefix"
          "PATH"
          ":"
          (lib.makeBinPath [ pkgs.ffmpeg-headless ])
        ];
        # Same ninja-hook hijack reaches here via mlx-whisper → mlx (see above).
        dontUseNinjaBuild = true;
        dontUseNinjaInstall = true;
        pythonImportsCheck = [ "voxscriber" ];
        doCheck = false;
      };
    in
    {
      home.packages = [ voxscriber transcribePipe.package ];

      # Pipe wrapper: read audio bytes on stdin, emit a Markdown transcript on
      # stdout. Co-located with the package (dendritic one-aspect-per-file), like
      # the +yt-dlp-transcript helper in modules/yt-dlp.nix. External .fish file
      # because the body uses $argv/globs/command-substitution that inline Nix
      # ''…'' would force-escape. Stage with `git add -N` before building.
      programs.fish.functions."+transcribe-pipe" = transcribePipe.function;
    };
}

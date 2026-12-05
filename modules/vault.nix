{ ... }:
{
  flake.modules.homeManager.vault = { config, pkgs, lib, ... }:
    let
      # The single source of truth for every Vault instance. Adding one is a
      # line here plus the secret declaration in hosts/<serial>/secrets.nix;
      # the commands, the `-address` aliases and the prefix matching all
      # follow from this set.
      #
      # legacyToken: additionally mirror the fresh token into the legacy
      # ~/.vault-token location after a successful login. Write-only: nothing
      # here (or in the token helper) ever reads that file — it exists solely
      # for tools that hardcode Path.of(user.home, ".vault-token"). Only
      # staging sets this, so a production token never lands there. May go
      # stale after a helper `erase` — accepted for a legacy shim.
      vaultEnvironments = {
        production = { addrFile = config.sops.secrets.vault_addr_production.path; };
        staging = {
          addrFile = config.sops.secrets.vault_addr_staging.path;
          legacyToken = true;
        };
      };

      # What a bare `+vault` (and interactive fish) talks to when nothing says
      # otherwise.
      defaultEnvironment = "staging";

      # Alphabetical, so the prefix matching below is deterministic.
      environmentNames = lib.attrNames vaultEnvironments;
      legacyEnvironments =
        lib.filter (n: vaultEnvironments.${n}.legacyToken or false) environmentNames;
      shellList = lib.concatMapStringsSep " " lib.escapeShellArg;

      # Token helper wired into ~/.vault: the Vault CLI calls it as
      # `vault-token-helper get|store|erase` with VAULT_ADDR in the
      # environment. Storing one token per address lets staging and production
      # logins coexist instead of clobbering the single ~/.vault-token.
      vaultTokenHelper = pkgs.writeShellApplication {
        name = "vault-token-helper";
        runtimeInputs = [ pkgs.coreutils ];
        text = ''
          addr="''${VAULT_ADDR:-}"
          addr="''${addr%/}"
          if [ -z "$addr" ]; then
            echo "vault-token-helper: VAULT_ADDR is not set" >&2
            exit 1
          fi
          dir="''${XDG_STATE_HOME:-$HOME/.local/state}/vault/tokens"
          file="$dir/$(printf '%s' "$addr" | sha256sum | cut -d' ' -f1)"

          case "''${1:-}" in
            get)
              # No token file means "not logged in": print nothing, exit 0.
              if [ -f "$file" ]; then
                cat "$file"
              fi
              ;;
            store)
              umask 077
              mkdir -p "$dir"
              chmod 700 "$dir"
              cat > "$file"
              ;;
            erase)
              rm -f "$file"
              ;;
            *)
              echo "usage: vault-token-helper get|store|erase" >&2
              exit 1
              ;;
          esac
        '';
      };

      # Shared by both wrappers: turns "prod", "p", "staging" or a literal URL
      # into an address, and says so loudly when it cannot. Generated from
      # vaultEnvironments above.
      resolverLib = ''
        vault_env_names=( ${shellList environmentNames} )
        vault_env_files=( ${shellList (map (n: vaultEnvironments.${n}.addrFile) environmentNames)} )
        vault_env_legacy=( ${shellList legacyEnvironments} )
        # Read by +vault only — the resolver is shared with +vault-login.
        # shellcheck disable=SC2034
        vault_env_default=${lib.escapeShellArg defaultEnvironment}

        # vault_resolve_env <value>
        # Sets VAULT_ENV_NAME (canonical name; empty for a literal URL) and
        # VAULT_ENV_ADDR. Never falls back silently: an unknown or ambiguous
        # value aborts, because a quiet fallback to the default would redirect
        # a production command without saying a word.
        vault_resolve_env() {
          local want="''${1-}" lower name file idx
          local matches=()
          local i
          # VAULT_ENV_NAME is read by +vault-login only.
          # shellcheck disable=SC2034
          VAULT_ENV_NAME=""
          VAULT_ENV_ADDR=""

          if [ -z "$want" ]; then
            echo "vault: empty address; expected a URL or one of: ''${vault_env_names[*]}" >&2
            return 1
          fi

          # Anything carrying a scheme is a literal address, passed through
          # untouched.
          case "$want" in
            *://*)
              VAULT_ENV_ADDR="$want"
              return 0
              ;;
          esac

          lower="''${want,,}"
          for i in "''${!vault_env_names[@]}"; do
            name="''${vault_env_names[i]}"
            # An exact match wins outright, so a name that happens to be a
            # prefix of another one stays reachable.
            if [ "$name" = "$lower" ]; then
              matches=( "$i" )
              break
            fi
            case "$name" in
              "$lower"*) matches+=( "$i" ) ;;
            esac
          done

          if [ "''${#matches[@]}" -eq 0 ]; then
            echo "vault: unknown environment '$want'; known: ''${vault_env_names[*]}" >&2
            return 1
          fi
          if [ "''${#matches[@]}" -gt 1 ]; then
            local candidates=()
            for i in "''${matches[@]}"; do
              candidates+=( "''${vault_env_names[i]}" )
            done
            echo "vault: '$want' is ambiguous; it matches: ''${candidates[*]}" >&2
            return 1
          fi

          idx="''${matches[0]}"
          name="''${vault_env_names[idx]}"
          file="''${vault_env_files[idx]}"
          if [ ! -r "$file" ]; then
            echo "vault: cannot read the address of '$name' at $file" >&2
            echo "       (sops-nix secret missing — has 'just switch' run?)" >&2
            return 1
          fi
          VAULT_ENV_ADDR="$(< "$file")"
          if [ -z "$VAULT_ENV_ADDR" ]; then
            echo "vault: the address file of '$name' is empty: $file" >&2
            return 1
          fi
          # shellcheck disable=SC2034
          VAULT_ENV_NAME="$name"
        }

        # vault_env_wants_legacy_token <canonical-name>
        vault_env_wants_legacy_token() {
          local n
          for n in "''${vault_env_legacy[@]}"; do
            if [ "$n" = "''${1-}" ]; then
              return 0
            fi
          done
          return 1
        }
      '';

      # `vault` itself is provided by Homebrew (hashicorp/tap/vault in
      # homebrew-common.nix) and is absent from the non-interactive PATH, so
      # both wrappers put /opt/homebrew on it themselves. No recursion risk:
      # these are named `+vault*`, not `vault`.
      #
      # APPENDED, not prepended. `vault` lives only there, so appending still
      # finds it — while a coreutils or similar under /opt/homebrew can no
      # longer shadow a wrapper's pinned runtimeInputs.
      homebrewPath = ''
        export PATH="$PATH:/opt/homebrew/bin:/opt/homebrew/sbin"
      '';

      # Filters Vault tokens out of `vault`'s stdout and stderr. `+vault token lookup`
      # prints the token (`id`), and that has landed in an agent's context more
      # than once. Python puts the resolved script directory on sys.path, so the
      # shared masker is found next to the script, through the bin/ symlink too.
      vaultMasked = pkgs.runCommand "vault-masked" { } ''
        mkdir -p $out/bin $out/libexec
        { echo '#!${pkgs.python3}/bin/python3'; cat ${./_files/vault/vault-masked.py}; } > $out/libexec/vault-masked.py
        chmod +x $out/libexec/vault-masked.py
        cp ${./_files/secret-mask/masker.py} $out/libexec/masker.py
        ln -s ../libexec/vault-masked.py $out/bin/vault-masked
      '';

      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
      environmentOption = {
        flags = [ "-address" "--address" ];
        arg = "ENVIRONMENT";
        complete = { choices = environmentNames; };
        desc = "The Vault instance: a full name, an unambiguous prefix or a literal URL. May stand anywhere before `--`; the last one wins.";
      };
      cli = {
        vault = {
          name = "+vault";
          summary = "vault for a named Vault environment, with tokens masked in the output";
          usage = [ "+vault [-address ENVIRONMENT] [--show-tokens] VAULT-ARGUMENT…" ];
          description = [
            ("Runs `vault` against the environment named by `-address`, by VAULT_ADDR, or else the default (${defaultEnvironment}). "
              + "The wrapper removes `-address` from the arguments and exports VAULT_ADDR instead, so the token helper "
              + "hands over the token of the same instance. Everything after `--` passes through untouched.")
            ("Tokens in the output are replaced by `***` unless `--show-tokens` is given. `+vault token lookup` prints the "
              + "token otherwise, and that has landed in an agent's context before.")
            "Known environments: ${lib.concatStringsSep ", " environmentNames}."
          ];
          options = [
            environmentOption
            { flags = [ "--show-tokens" ]; desc = "Do not mask tokens in the output. The wrapper consumes this option; vault never sees it."; }
          ];
          environment = [
            { name = "VAULT_ADDR"; desc = "Environment name or URL when `-address` is absent."; }
          ];
          exit_codes = [
            { code = 1; desc = "`-address` without a value, or an unknown environment."; }
            { code = 127; desc = "vault is not on PATH (brew install hashicorp/tap/vault)."; }
            { code = "N"; desc = "Otherwise the exit code of vault."; }
          ];
          wraps = { command = "vault"; help = [ "vault" "-h" ]; };
          see_also = [ "+vault-login" "vault(1)" ];
        };
        login = {
          name = "+vault-login";
          summary = "log in to a Vault environment with OIDC or a token";
          usage = [ "+vault-login ENVIRONMENT [TOKEN | -]" ];
          description = [
            ("Logs in to one environment: a full name or an unambiguous prefix (`+vault-login p` is enough). There is no default, "
              + "so a login never lands in the wrong instance because an argument was forgotten. Without a token it uses OIDC; "
              + "when OIDC fails it prints how to get a token from the web UI and asks for it without echo.")
            ("A token as an argument is readable in `ps`; the wrapper warns. Pass `-` to read the token from stdin, "
              + "or give no token and let it ask. The token never becomes an argument of `vault`.")
            "Known environments: ${lib.concatStringsSep ", " environmentNames}."
          ];
          positionals = [
            { name = "ENVIRONMENT"; desc = "Name or unambiguous prefix."; complete = { choices = environmentNames; }; }
            { name = "[TOKEN|-]"; desc = "A token, or `-` to read it from stdin. Without it: OIDC."; }
          ];
          exit_codes = [
            { code = 0; desc = "Logged in."; }
            { code = 1; desc = "No environment given, unknown environment, empty token or failed login."; }
            { code = 127; desc = "vault is not on PATH."; }
          ];
          see_also = [ "+vault" ];
        };
      };

      # Runs `vault` with `-address=<environment>` resolved — full name, or any
      # unambiguous prefix, or a literal URL.
      #
      # Tokens in the output are masked as `***` unless `--show-tokens` is given
      # (consumed here like `-address`, never passed on); see vaultMasked above.
      vaultCli = plusCli.shellApp {
        cli = cli.vault;
        beforeHelp = homebrewPath;
        text = ''
          ${homebrewPath}
          ${resolverLib}

          # Consume every -address/--address, in the "=" form and the
          # space-separated one; the last occurrence wins, as in Go's flag
          # package. The flag is REMOVED rather than rewritten in place, and
          # that is the whole point: VAULT_ADDR below already carries the
          # answer, while a rewritten flag left standing counts as a positional
          # argument to Vault, which parses flags only BEFORE the positionals.
          # Measured while it still rewrote in place:
          #
          #   $ +vault kv get secret/x -address=https://b.invalid:8200
          #   Command flags must be provided before positional arguments. …
          #   Too many arguments (expected 1, got 2)            # exit 1
          #
          # So the command did NOT reach the instance that was typed; it
          # aborted. `token lookup` and `version` tolerate a surplus argument,
          # which is why it went unnoticed. Removing the flag honours the
          # intent wherever it stands, and Vault's positional warning never
          # fires. Everything after `--` passes through untouched — a
          # `-address` there belongs to the command, not to us.
          args=()
          show_tokens=0
          addr_value=""
          addr_found=0
          passthrough=0
          while [ "$#" -gt 0 ]; do
            if [ "$passthrough" -eq 1 ]; then
              args+=( "$1" )
              shift
              continue
            fi
            case "$1" in
              --)
                passthrough=1
                args+=( "$1" )
                shift
                ;;
              --show-tokens)
                show_tokens=1
                shift
                ;;
              -address=*|--address=*)
                addr_value="''${1#*=}"
                addr_found=1
                shift
                ;;
              -address|--address)
                if [ "$#" -lt 2 ]; then
                  echo "+vault: -address needs a value" >&2
                  exit 1
                fi
                addr_value="$2"
                addr_found=1
                shift 2
                ;;
              *)
                args+=( "$1" )
                shift
                ;;
            esac
          done

          if [ "$addr_found" -eq 1 ]; then
            vault_resolve_env "$addr_value"
          else
            # No flag, so resolve VAULT_ADDR — which makes
            # `VAULT_ADDR=prod +vault …` work too — or the default.
            vault_resolve_env "''${VAULT_ADDR:-$vault_env_default}"
          fi

          # The whole point of this wrapper. Vault starts the external token
          # helper with an unmodified os.Environ(), so the helper only ever
          # sees VAULT_ADDR and never -address. Measured both ways against a
          # host that does not resolve, so no production request was made:
          # with VAULT_ADDR unset the helper aborts ("VAULT_ADDR is not set"),
          # with it set the helper hands over THAT environment's token while
          # the request goes to the -address target. Both exit 2 — the exit
          # code does not tell them apart. Without this line a
          # `-address=production` command would be signed with the staging
          # token.
          export VAULT_ADDR="$VAULT_ENV_ADDR"

          if ! command -v vault > /dev/null; then
            echo "+vault: no 'vault' on PATH (brew install hashicorp/tap/vault)" >&2
            exit 127
          fi

          if [ "$show_tokens" -eq 1 ]; then
            exec vault "''${args[@]}"
          fi
          exec ${vaultMasked}/bin/vault-masked -- vault "''${args[@]}"
        '';
      };

      # OIDC login against one environment, resolved the same way. A token,
      # when one is supplied, never becomes an argv element of `vault`.
      vaultLogin = plusCli.shellApp {
        cli = cli.login;
        # chmod pinned rather than taken from PATH: a missing one would fail
        # AFTER a successful login, under errexit and without a word about it.
        runtimeInputs = [ pkgs.coreutils ];
        text = ''
          ${homebrewPath}
          ${resolverLib}

          # No default environment on purpose: a login should never land in
          # the wrong instance because an argument was forgotten.
          if [ "$#" -lt 1 ]; then
            echo "usage: +vault-login <environment> [<token> | -]" >&2
            echo "       environments: ''${vault_env_names[*]}" >&2
            echo "       an unambiguous prefix is enough, e.g. '+vault-login p'" >&2
            echo "       '-' reads the token from stdin; with no token, OIDC is used" >&2
            exit 1
          fi

          vault_resolve_env "$1"

          # Force the address: interactive fish exports VAULT_ADDR (the
          # default environment), which would otherwise silently redirect this
          # login to the wrong vault.
          export VAULT_ADDR="$VAULT_ENV_ADDR"

          # The same guard +vault has, and here for a sharper reason: without
          # it a missing Homebrew vault surfaces as "OIDC login failed" plus
          # web-UI instructions, sending the reader to the Vault side where
          # nothing is broken. From Raycast (@raycast.mode compact) only that
          # one misleading line is even visible.
          if ! command -v vault > /dev/null; then
            echo "+vault-login: no 'vault' on PATH (brew install hashicorp/tap/vault)" >&2
            exit 127
          fi

          write_legacy_token() {
            if ! vault_env_wants_legacy_token "$VAULT_ENV_NAME"; then
              return 0
            fi
            local token
            token="$(${lib.getExe vaultTokenHelper} get)"
            if [ -n "$token" ]; then
              umask 077
              printf '%s' "$token" > "$HOME/.vault-token"
              chmod 600 "$HOME/.vault-token"
            fi
          }

          # Hands the token to vault on STDIN. argv is readable through `ps` by
          # every process of this user for the lifetime of the command, so a
          # token arriving as $2 is already exposed before this runs — hence the
          # warning there, and the two other ways in.
          login_with_token() {
            printf '%s' "$1" | vault login -address "$VAULT_ADDR" -no-print -
          }

          # Reads into TOKEN_VALUE without echoing, from /dev/tty rather than
          # stdin so it still works when stdin is a pipe. Returns 1 when there
          # is no terminal to ask — the Raycast case.
          TOKEN_VALUE=""
          prompt_for_token() {
            [ -r /dev/tty ] || return 1
            printf 'Vault token for %s (input hidden): ' "$VAULT_ADDR" > /dev/tty
            IFS= read -rs TOKEN_VALUE < /dev/tty || { printf '\n' > /dev/tty; return 1; }
            printf '\n' > /dev/tty
            [ -n "$TOKEN_VALUE" ]
          }

          if [ "$#" -ge 2 ]; then
            if [ "$2" = "-" ]; then
              IFS= read -r TOKEN_VALUE || true
            else
              TOKEN_VALUE="$2"
              echo "+vault-login: the token came in as an argv element and was" >&2
              echo "              readable in 'ps' for the lifetime of this command." >&2
              echo "              Prefer '+vault-login $1', which asks for it, or" >&2
              echo "              pipe it in: ... | +vault-login $1 -" >&2
            fi
            if [ -z "$TOKEN_VALUE" ]; then
              echo "+vault-login: empty token" >&2
              exit 1
            fi
            if login_with_token "$TOKEN_VALUE"; then
              write_legacy_token
              echo "Logged in to $VAULT_ADDR with the provided token."
              exit 0
            fi
            echo "+vault-login: token login against $VAULT_ADDR failed (see above)." >&2
            exit 1
          fi

          if vault login -method=oidc -address "$VAULT_ADDR" -no-print; then
            write_legacy_token
            # NOT "check your web browser": -method=oidc blocks until the
            # callback returns, so by the time this prints there is nothing
            # left to do there.
            echo "Logged in to $VAULT_ADDR via OIDC."
            exit 0
          fi

          echo "" >&2
          echo "OIDC login against VAULT_ADDR=$VAULT_ADDR failed." >&2
          echo "Log in via the web UI to grab a token:" >&2
          echo "  $VAULT_ADDR/ui/vault/secrets" >&2
          echo "(the direct URL returns an Internal Server Error)." >&2
          if prompt_for_token; then
            if login_with_token "$TOKEN_VALUE"; then
              write_legacy_token
              echo "Logged in to $VAULT_ADDR with the provided token."
              exit 0
            fi
            echo "+vault-login: that token did not work either (see above)." >&2
            exit 1
          fi
          echo "Then hand it over without argv and without shell history:" >&2
          echo "   printf %s '<token>' | +vault-login $1 -" >&2
          exit 1
        '';
      };
    in
    {
      home.packages = [
        vaultCli
        vaultLogin
      ];

      # The `-address` trap is a property of this machine, not of any one
      # repository, so it ships as a global agent rule — and it ships from
      # here, so it only reaches hosts that actually import this aspect.
      my.ai.extraRules = [ ./_files/vault/rules/vault-address.md ];

      home.file.".vault".text = ''
        token_helper = "${lib.getExe vaultTokenHelper}"
      '';

      # Default plain `vault` to the default instance. Reads the secret at
      # runtime so the address never lands in the Nix store; intentionally
      # plain fish (no promptInit.fish helpers) to avoid init-order
      # dependencies between modules.
      programs.fish.interactiveShellInit =
        let addrFile = vaultEnvironments.${defaultEnvironment}.addrFile; in
        ''
          if not set -q VAULT_ADDR; and test -r "${addrFile}"
            set -gx VAULT_ADDR (command cat "${addrFile}")
          end
        '';
    };

  perSystem = { pkgs, ... }: {
    # Same python3 the tool ships with; the masker is copied next to the script.
    checks.vault-masked = pkgs.runCommand "vault-masked-check" { nativeBuildInputs = [ pkgs.python3 ]; } ''
      export PYTHONDONTWRITEBYTECODE=1
      cp ${./_files/vault/vault-masked.py} vault-masked.py
      cp ${./_files/secret-mask/masker.py} masker.py
      cp ${./_files/vault/test_vault_masked.py} test_vault_masked.py
      python3 test_vault_masked.py
      touch $out
    '';
  };
}

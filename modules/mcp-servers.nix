{ inputs, config, ... }:
let
  aiOptions = config.flake.modules.homeManager.ai-options;
in
{
  flake.modules.homeManager.mcp-servers = { config, pkgs, lib, ... }:
    let
      loadSecretsLib = builtins.readFile ./_files/shell/load-secrets.sh;

      # Pinned NPM versions for `npx -y <pkg>@<ver>` wrappers. Picks
      # must be at least 14 days old (matches the cooldown enforced by
      # supply-chain-hardening.nix for unpinned installs) and account
      # for known-bad versions. mcp-remote < 0.1.38 has runtime
      # regressions and supply-chain risk and must not be used.
      npmVersions = {
        mcp-remote = "0.15.2";
        context7-mcp = "4.4.4";
      };

      # Atlassian Rovo MCP, v2 (https://mcp.atlassian.com/v2/mcp), replaces the Docker
      # image of mcp-atlassian (sooperset) since 2026-12-04, by the owner's decision.
      # It speaks streamable HTTP, so Claude reaches it remote and lazily
      # (modules/mcp-clients.nix); this wrapper serves the clients that cannot.
      #
      # Auth, measured 2026-12-04: Basic (`user:token`) and Bearer both got 200 with the
      # scoped `atlassian_mcp_token`. Basic is what Atlassian documents for personal
      # tokens, so Basic it is. The v1 endpoint showed only 6 Teamwork Graph tools; v2
      # shows 26, among them the Jira ones. A tool list is NOT proof of access: a real
      # call fails with "You don't have permission to connect via API token" until an
      # org admin allows API token authentication for the Rovo MCP server. Check with a
      # real read, never with tools/list.
      #
      # Like +mcp-travily, the credential travels as a header VARIABLE that mcp-remote
      # expands itself, so `ps` shows the pattern and never the value. The user name is
      # the Jira account (jira_username); there is no second e-mail secret.
      mcp-atlassian = (pkgs.writeShellApplication {
        name = "+mcp-atlassian";
        runtimeInputs = [ pkgs.nodejs_24 pkgs.coreutils ];
        text = ''
          ${loadSecretsLib}
          load_from_secret ATLASSIAN_MCP_USER  jira_username
          load_from_secret ATLASSIAN_MCP_TOKEN atlassian_mcp_token
          require_secrets ATLASSIAN_MCP_USER ATLASSIAN_MCP_TOKEN
          # coreutils base64 wraps at 76 characters; the header must be one line.
          ATLASSIAN_MCP_BASIC="$(printf '%s:%s' "$ATLASSIAN_MCP_USER" "$ATLASSIAN_MCP_TOKEN" | base64 | tr -d '\n')"
          export ATLASSIAN_MCP_BASIC
          unset ATLASSIAN_MCP_USER ATLASSIAN_MCP_TOKEN
          # SC2016 is the point: the single quotes keep bash from expanding it.
          # shellcheck disable=SC2016
          exec npx -y "mcp-remote@${npmVersions.mcp-remote}" "https://mcp.atlassian.com/v2/mcp" \
            --header 'Authorization: Basic ''${ATLASSIAN_MCP_BASIC}'
        '';
      });

      mcp-context7 = (pkgs.writeShellApplication {
        name = "+mcp-context7";
        runtimeInputs = [ pkgs.nodejs_24 ];
        text = ''
          ${loadSecretsLib}
          load_from_secret CONTEXT7_API_KEY context7_api_key
          require_secrets CONTEXT7_API_KEY
          # No --api-key: the server falls back to the variable itself
          # (dist/index.js in 3.2.1: `cliOptions.apiKey || process.env.CONTEXT7_API_KEY`),
          # and an argument would put the key into `ps -Ao args` for every
          # process of this user.
          # Argv-free since 2026-09-11.
          exec npx -y "@upstash/context7-mcp@${npmVersions.context7-mcp}"
        '';
      });

      mcp-javadocs = (pkgs.writeShellApplication {
        name = "+mcp-javadocs";
        runtimeInputs = [ pkgs.nodejs_24 ];
        text = ''
          exec npx -y "mcp-remote@${npmVersions.mcp-remote}" https://www.javadocs.dev/mcp
        '';
      });

      mcp-monitoring = (pkgs.writeShellApplication {
        name = "+mcp-monitoring";
        runtimeInputs = [ pkgs.nodejs_24 ];
        text = ''
          ${loadSecretsLib}
          load_from_secret MONITORING_MCP_URL monitoring_mcp_url
          require_secrets MONITORING_MCP_URL
          # Legacy SSE endpoint, hence the mcp-remote bridge. The URL comes
          # from sops because it names internal infrastructure; it is no
          # credential, so showing up in `ps` argv is acceptable.
          exec npx -y "mcp-remote@${npmVersions.mcp-remote}" "$MONITORING_MCP_URL"
        '';
      });

      mcp-travily = (pkgs.writeShellApplication {
        name = "+mcp-travily";
        runtimeInputs = [ pkgs.nodejs_24 ];
        text = ''
          ${loadSecretsLib}
          load_from_secret TRAVILY_API_KEY travily_api_key
          require_secrets TRAVILY_API_KEY
          # The key travels as a header VARIABLE, never as a value in argv.
          # mcp-remote expands `''${VAR}` inside header values from its own
          # environment (0.1.38, dist/chunk-65X3S4HB.js:20851:
          # `value.replace(/\$\{([^}]+)}/g, … process.env[envVarName])`), and
          # load_from_secret has exported the variable already. Its log names
          # the pattern, never the value. Until 2026-09-11 the key sat in the
          # URL (`?tavilyApiKey=…`), which `ps -Ao args` printed to every
          # process of this user.
          # What ps shows now is the literal `''${TRAVILY_API_KEY}`. The Bearer
          # form is the one claude has used at this endpoint since 2026-09-10.
          # SC2016 is the point: the single quotes keep bash from expanding it.
          # shellcheck disable=SC2016
          exec npx -y "mcp-remote@${npmVersions.mcp-remote}" "https://mcp.tavily.com/mcp/" \
            --header 'Authorization: Bearer ''${TRAVILY_API_KEY}'
        '';
      });

      devenvPkg = inputs.devenv.packages.${pkgs.stdenv.hostPlatform.system}.devenv;

      # Requires devenv.nix in the working directory. Otherwise the MCP server
      # exits during startup and clients may report it as failed.
      # Example error: File devenv.nix does not exist.
      mcp-devenv = (pkgs.writeShellApplication {
        name = "+mcp-devenv";
        runtimeInputs = [ devenvPkg ];
        text = ''
          exec devenv mcp "$@"
        '';
      });

      # THE single source of truth. One entry per MCP server.
      #
      #   stdio   the +mcp-<name> writeShellApplication. It is what lands on
      #           PATH, and it is the fallback transport for every agent that
      #           cannot (yet) speak remote.
      #
      #   remote  present only where the SAME server is reachable as a
      #           streamable HTTP MCP endpoint. Measured 2026-09-10 by POSTing
      #           `initialize` (protocol 2025-06-18) at each one.
      #     .url   the endpoint
      #     .auth  null                               -- no credential needed
      #            { kind = "bearer"; secret; var; }  -- Authorization: Bearer
      #
      # NOTE WHAT THIS SHAPE CANNOT EXPRESS: a credential VALUE. `secret` is a
      # sops-nix FILE NAME under $XDG_CONFIG_HOME/sops-nix/secrets, read at
      # runtime; `var` is the env var it is loaded into. There is no field a
      # secret can be written into, so no client renderer can leak one into
      # /nix/store even by mistake. That is the point of the shape.
      #
      catalog = {
        context7 = {
          stdio = mcp-context7;
          remote = {
            url = "https://mcp.context7.com/mcp";
            auth = { kind = "bearer"; secret = "context7_api_key"; var = "CONTEXT7_API_KEY"; };
          };
        };
        devenv = {
          stdio = mcp-devenv;
          # Temporary: https://github.com/cachix/devenv/issues/3065
          # Keep the wrapper for later reactivation; the skill uses direct CLI calls.
          # Set my.ai.mcp.servers.devenv.enable = true once the fix is verified.
          enable = lib.mkDefault false;
        };
        # Complemented, not replaced, by modules/devdocs.nix's offline
        # `+devdocs` (openjdk~25 plus Kotlin/Groovy/Scala/Spring
        # Boot/Clojure among its 39 docs): this MCP is the only source for
        # an arbitrary third-party Maven artifact's javadoc, which devdocs
        # cannot serve at all. It also fails/times out repeatedly in
        # practice (the reason devdocs.nix exists), and the `devdocs` skill
        # tells an agent to try +devdocs first for anything the JDK itself
        # covers. Revisit removing this entry only if DevDocs' openjdk
        # coverage is verified sufficient for the symbols people actually
        # ask about AND a replacement source for third-party GAV coordinates
        # exists -- until then this stays, the same self-removing-comment
        # style as the pin assertions in modules/agents.nix.
        javadocs = {
          stdio = mcp-javadocs;
          remote = { url = "https://www.javadocs.dev/mcp"; auth = null; };
        };
        travily = {
          stdio = mcp-travily;
          # kind = "bearer", NOT the ?tavilyApiKey= query parameter the stdio
          # wrapper uses: measured 2026-09-10, tavily answers 200 to an
          # Authorization: Bearer header and 401 to no auth at all. That is the
          # difference between a key that can live in a headersHelper and a key
          # that would have to be baked into a URL in /nix/store.
          remote = {
            url = "https://mcp.tavily.com/mcp/";
            auth = { kind = "bearer"; secret = "travily_api_key"; var = "TRAVILY_API_KEY"; };
          };
        };
      }
      // lib.optionalAttrs config.my.ai.atlassian.enable {
        # Remote with Basic auth: only Claude carries it (authKinds in mcp-clients.nix); the
        # other clients use the stdio wrapper. The user name is the sops file jira_username.
        atlassian = {
          stdio = mcp-atlassian;
          remote = {
            url = "https://mcp.atlassian.com/v2/mcp";
            auth = {
              kind = "basic";
              secret = "atlassian_mcp_token";
              userSecret = "jira_username";
              var = "ATLASSIAN_MCP_TOKEN";
            };
          };
        };
      }
      # stdio only: the endpoint speaks legacy SSE and its URL lives in sops,
      # so there is no `remote` entry (it would need the URL as a literal).
      // lib.optionalAttrs config.my.ai.monitoring.enable { monitoring = { stdio = mcp-monitoring; }; };

    in
    {
      imports = [ aiOptions ];
      config = lib.mkIf config.my.ai.mcp.enable {
        my.ai.mcp.servers = catalog;
        home.packages = map (s: s.stdio) (lib.attrValues config.my.ai.mcp.servers);
      };
    };
}

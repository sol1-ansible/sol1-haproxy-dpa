# Variables

Everything the role reads, grouped by where it ends up. Defaults come from
`defaults/main.yml` unless marked otherwise.

Variables whose default is OS specific are declared in `vars/<os>.yml` with a
`default_` prefix (for example `default_haproxy_version`). Set the name without the
prefix (`haproxy_version`) in inventory to override it. Never set the `default_` or
`_`-prefixed names yourself.

## Installation and role control

| Variable | Default | Description |
| --- | --- | --- |
| `haproxy_version` | `3.2` | Major.minor to install. Debian uses `https://haproxy.debian.net` (`<release>-backports-<version>`), Ubuntu uses `ppa:vbernat/haproxy-<version>`. EL installs the distribution package and ignores this value. The role reinstalls when the installed version does not start with this value. |
| `haproxy_config_dir` | `/etc/haproxy` | Where `haproxy.cfg` and the `errors/`, `certs/`, `acls/` sub-directories live. |
| `haproxy_certs_dir` | `<haproxy_config_dir>/certs` | Where `certificates` are written and the default `crt-base`. |
| `certificates` | unset | List of `{name, content}`. Each is written to `<haproxy_certs_dir>/<name>` as `haproxy:haproxy` mode `0640` with `no_log`. Usually comes from Vault. |
| `haproxy_acl_files` | `[]` | Map/ACL files for `map_*` and `-f` ACL lookups. Each item has `content` (list of lines) and either `name` (written to `<haproxy_config_dir>/acls/<name>`) or `dest` (absolute path). |

## Data Plane API

Only read when `haproxy_dataplaneapi_enabled` is `true`. See
[dataplaneapi.md](dataplaneapi.md) for how they fit together.

| Variable | Default | Description |
| --- | --- | --- |
| `haproxy_dataplaneapi_enabled` | `false` | Hand ownership of `haproxy.cfg` to dataplaneapi and push the configuration through its API. |
| `haproxy_dataplaneapi_rebootstrap` | `false` | For one run: rewrite the bootstrap `haproxy.cfg` even though dataplaneapi already owns it (for example to rotate the API password). Everything dataplaneapi holds is re-pushed in the same run. |
| `dataplaneapi_version` | `3.3.5` | Release downloaded from GitHub (`dataplaneapi_<version>_linux_<arch>.deb` or `.rpm`). |
| `dataplaneapi_config_dir` | `/etc/dataplaneapi` | Location of `dataplaneapi.yml`. |
| `dataplaneapi_haproxy_userlist` | `dataplaneapi` | Name of the HAProxy userlist dataplaneapi authenticates against. The role adds it to `haproxy.cfg` unless `haproxy_userlists` already defines one with that name. |
| `dataplaneapi_haproxy_user` | `dataplaneapi` | API user name. |
| `dataplaneapi_haproxy_password` | `dataplaneapi` | API password. **Override this**; the default only exists so test playbooks run. Written to `haproxy.cfg` as `insecure-password`. |
| `dataplaneapi_host` | `127.0.0.1` | Listen address for the API. `0.0.0.0` is accepted; the role then talks to `127.0.0.1`. |
| `dataplaneapi_port` | `5555` | Listen port. |
| `dataplaneapi_scheme` | `[http]` | Schemes dataplaneapi serves. The role connects with the first one. |
| `dataplaneapi_haproxy_reload_delay` | `5` | Seconds dataplaneapi waits before reloading after a change. The role polls the reload status every 2 seconds for `reload_delay + 12` attempts. |
| `dataplaneapi_log_target` | `stdout` | `log_to` in `dataplaneapi.yml`. |
| `dataplaneapi_log_level` | `info` | `log_level` in `dataplaneapi.yml`. |

## global section

| Variable | Default | Description |
| --- | --- | --- |
| `haproxy_global_log` | two `/dev/log` entries (`local0`, `local1 notice`) | List of `{address, facility, length, level, minlevel}`. Set to `false` to render no `log` lines. |
| `haproxy_global_chroot` | unset | `chroot` directory. |
| `haproxy_global_stats` | one socket, `timeout 30s` | `sockets`: list of `{listen, param}`; `timeout`: stats timeout. Default socket is `/run/haproxy/admin.sock` on Debian/Ubuntu and `/var/lib/haproxy/stats` on EL, with `mode 660` and `level admin`. Data Plane API mode needs at least one socket. |
| `haproxy_global_user` / `haproxy_global_group` | `haproxy` | Process user and group. Also used as the owner of files the role writes. |
| `haproxy_global_daemon` | `true` | Render `daemon`. Harmless under systemd, which starts HAProxy with `-Ws`. |
| `haproxy_global_master_worker` | `false` | Render `master-worker`. |
| `haproxy_global_maxconn` | unset | Global `maxconn`. |
| `haproxy_global_ca_base` | `/etc/ssl/certs` | `ca-base`. `false` disables. |
| `haproxy_global_crt_base` | `<haproxy_certs_dir>` | `crt-base`, the directory relative `crt` paths resolve against. `false` disables. |
| `haproxy_global_ssl_default_bind_ciphers` | legacy list, see defaults | `ssl-default-bind-ciphers`. `false` disables. |
| `haproxy_global_ssl_default_bind_ciphersuites` | `''` | TLS 1.3 `ssl-default-bind-ciphersuites`. Empty disables. |
| `haproxy_global_ssl_default_bind_options` | `no-sslv3` | `ssl-default-bind-options`. `false` disables. |
| `haproxy_global_ssl_default_server_ciphers` | legacy list, see defaults | `ssl-default-server-ciphers`. `false` disables. |
| `haproxy_global_ssl_default_server_ciphersuites` | `''` | TLS 1.3 `ssl-default-server-ciphersuites`. Empty disables. |
| `haproxy_global_ssl_default_server_options` | `no-sslv3` | `ssl-default-server-options`. `false` disables. |
| `haproxy_global_ssl_engines` | `[]` | List of `{name, algos}` rendered as `ssl-engine`. |
| `haproxy_global_ssl_mode_async` | `false` | Render `ssl-mode-async`. |
| `haproxy_global_nbthread` | unset | `nbthread`. |
| `haproxy_global_tune` | `[]` | List of `{key, value}` rendered as `tune.<key> <value>`. |
| `haproxy_global_option` | `[]` | Arbitrary lines, for example `lua-load /etc/haproxy/acme.lua`. |
| `haproxy_global_peers` | `[]` | List of `{name, peers: [{name, listen}]}`. Rendered as `peers` sections after `global`. |
| `haproxy_global_raw_options` | `[]` | Arbitrary lines appended to `global`. |

## defaults section

| Variable | Default | Description |
| --- | --- | --- |
| `haproxy_defaults_name` | `ansible_managed` | Name of the `defaults` section. Every frontend, backend and listen is rendered with `from <name>` so inheritance is explicit in the file and in the API. Needs HAProxy 2.4 or newer. Set to `''` for an anonymous section (dataplaneapi then names it `unnamed_defaults_1` when it rewrites the file). |
| `haproxy_defaults_log` | `global` | `log`. `false` disables. |
| `haproxy_defaults_logformat` | unset | `log-format`. |
| `haproxy_defaults_mode` | `http` | `mode`. `false` disables. |
| `haproxy_defaults_source` | unset | `source`. |
| `haproxy_defaults_option` | `[httplog, dontlognull]` | `option` lines. `false` disables. |
| `haproxy_defaults_no_option` | `[]` | `no option` lines. |
| `haproxy_defaults_timeout` | connect 5000, client 50000, server 50000 | List of `{type, timeout}`. `false` disables. |
| `haproxy_defaults_errorfile` | 403, 503, 504 from `files/` | List of `{code, file}`. The role copies its own `files/<code>.http` to each `file` path, so every code listed must have a page in the role's `files/` directory (403, 503 and 504 ship with it). For other codes use `haproxy_defaults_raw_options` with an `errorfile` line pointing at a page that already exists on the host. `false` disables. |
| `haproxy_defaults_compression` | `[]` | List of `{name, value}`. |
| `haproxy_defaults_server_params` | `[]` | Rendered as one `default-server` line. |
| `haproxy_defaults_raw_options` | `[]` | Arbitrary lines appended to `defaults`. |

## frontend, backend and listen sections

`haproxy_frontend`, `haproxy_backend` and `haproxy_listen` are lists of dictionaries,
one per section, all defaulting to `[]`. Keys render in the order the templates define,
not the order in the dictionary. The table says which section types accept each key.

| Key | Sections | Description |
| --- | --- | --- |
| `name` | all | Section name. Required. |
| `description` | all | `description`. |
| `bind` | frontend, listen | Required. List of `{listen, param}`; `param` is a list of bind keywords, for example `[ssl, 'crt /etc/haproxy/certs/']`. |
| `mode` | all | `mode`. Required, except on a backend that only has `stats`. |
| `balance` | backend, listen | Backend defaults to `roundrobin`; listen only renders it when set. |
| `maxconn` | frontend, listen | `maxconn`. |
| `source` | backend, listen | `source`. |
| `option` / `no_option` | all | Lists rendered as `option X` / `no option X`. |
| `logformat` | frontend | `log-format`. |
| `no_log` | all | `true` renders `no log`. |
| `timeout` | all | List of `{type, timeout}`. |
| `acl` | all | List of `{string}` rendered as `acl <string>`. |
| `capture` | frontend, listen | List of `{type, name, length}`. |
| `stick` | all | List of `{table, stick_on}`. Frontends render only `stick-table`. |
| `http_check` | backend, listen | `http-check <value>`. |
| `tcp_check` | backend, listen | List of strings rendered as `tcp-check <string>`. |
| `cookie` | backend | `cookie <value>`. |
| `persist` | backend | List rendered as `persist <value>`. |
| `tcp_request_inspect_delay` | all | List of `{timeout}`. |
| `tcp_request_connection` / `tcp_request_session` | frontend, listen | List of `{action, cond}`. |
| `tcp_request_content` | all | List of `{action, cond}`. |
| `http_request` / `http_response` | all | List of `{action, param, cond}` rendered as `http-request <action> <param> <cond>`. |
| `redirect` | frontend, listen | List of `{string, cond}`. |
| `compression` | all | List of `{name, value}`. |
| `use_backend` | frontend | String or list of strings, each rendered as `use_backend <string>`. Every backend named here must exist in `haproxy_backend`, or validation fails. |
| `default_backend` | frontend | `default_backend`. |
| `stats` | backend, listen | `{enable, uri, refresh, admin, options, auth: [{user, passwd}]}`. |
| `default_server_params` | backend, listen | Rendered as one `default-server` line. |
| `server` | backend, listen | List of `{name, listen, param}`. |
| `server_template` | backend, listen | `{name, num, fqdn, port, param}`. |
| `retry_on` | backend, listen | List rendered as one `retry-on` line. |
| `retries` | backend, listen | `retries`. |
| `errorfile` | all | List of `{code, file}`. |
| `raw_options` | all | Arbitrary lines appended to the section. |
| `bind_process` | all | Legacy. Renders `bind-process`, which HAProxy removed in 2.5. Fails validation on the default version. |
| `reqadd`, `rspadd`, `reqdel`, `reqidel`, `rspdel`, `rspidel`, `reqrep`, `reqirep`, `rsprep`, `rspirep` | all | Legacy header rewriting keywords, removed in HAProxy 2.1. Kept so old inventories render, but they fail validation on the default version. Use `http_request` / `http_response` instead. |

## userlist section

`haproxy_userlists` (default `[]`) is a list of `{name, groups, users}`. `groups` is an
optional list of group names, rendered as `group <name>` lines. Each user has `name`,
one of `password` (hash) or `insecure_password` (plain text), and an optional `groups`
list; every group a user names must be declared in the userlist's `groups` or HAProxy
rejects the file. In Data Plane API mode the role appends a userlist named
`dataplaneapi_haproxy_userlist` unless you already define one with that name, in which
case yours must contain the API user.

## resolvers section

`haproxy_resolvers` (default `[]`) is a list of:

| Key | Description |
| --- | --- |
| `name` | Resolver section name. Required. |
| `nameservers` | Required. List of `{name, listen}`, for example `{name: google, listen: 8.8.8.8:53}`. |
| `accepted_payload_size` | `accepted_payload_size`. |
| `parse_resolv_conf` | `true` renders `parse-resolv-conf`. |
| `resolve_retries` | `resolve_retries`. |
| `hold` | Dictionary of status to period, for example `{valid: 10s, nx: 30s}`. |
| `timeout` | Dictionary of event to time, for example `{resolve: 1s, retry: 1s}`. |

## Internal variables

Names starting with `_` are computed in `vars/` and `tasks/preflight.yml` and are not
meant to be set from inventory. The useful ones to know when reading the tasks:

| Variable | Meaning |
| --- | --- |
| `_haproxy_config_file` | `<haproxy_config_dir>/haproxy.cfg`. |
| `_haproxy_install_required` | Installed HAProxy version does not match `haproxy_version`. |
| `_dataplaneapi_install_required` | API mode is on and the installed dataplaneapi version differs from `dataplaneapi_version`. |
| `_haproxy_cfg_managed_by_dpa` | API mode is on, the `.dpa` marker exists and `haproxy_dataplaneapi_rebootstrap` is off. Decides whether the run templates `haproxy.cfg` or pushes through the API. |
| `_dataplaneapi_base_url` | `<scheme>://<host>:<port>/v3`, the API the role talks to from the target host. |
| `_haproxy_render_full` | Set by the sync task so the template renders every section instead of the bootstrap subset. |

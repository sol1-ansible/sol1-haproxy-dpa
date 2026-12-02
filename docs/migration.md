# Migrating from sol1.haproxy

`sol1.haproxy_dpa` reads the same `haproxy_*` dataset as `sol1.haproxy` (v1.4.x). A host
can be moved by swapping the role name in the playbook and, when wanted, switching on
the Data Plane API. This page lists what is identical, what changed and the order to do
it in.

## Compatible as-is

These variables have the same name, shape and meaning in both roles:

* `haproxy_version`
* `haproxy_global_*` (log, chroot, stats, user, group, daemon, master_worker, maxconn,
  ca_base, crt_base, all `ssl_default_*`, ssl_engines, ssl_mode_async, nbthread, tune,
  option, peers, raw_options)
* `haproxy_defaults_*` (log, logformat, mode, source, option, no_option, timeout,
  errorfile, compression, raw_options)
* `haproxy_listen`, `haproxy_frontend`, `haproxy_backend`, including every per-section
  key listed in [variables.md](variables.md)
* `haproxy_userlists`
* `haproxy_resolvers`
* `haproxy_acl_files` (items with `dest` and `content`)
* `certificates` (items with `name` and `content`)

## Renamed

| sol1.haproxy | sol1.haproxy_dpa |
| --- | --- |
| `haproxy_default_server_params` | `haproxy_defaults_server_params` |

## Removed

These are no longer read. Setting them has no effect.

| Variable | Why |
| --- | --- |
| `haproxy_ssl_map` | Copying certificate files from the controller. Use `certificates` (content from Vault) or ship the files with another role. |
| `haproxy_conf_template` | The config is now rendered from one template per section, and in API mode the template is not the final file. Use `raw_options` for keywords the role does not model. |
| `haproxy_conf_tmp_file` | A failed validation always leaves the rendered file at `/tmp/haproxy.cfg` (template mode) or `/etc/haproxy/haproxy.cfg.ansible` (API mode). |
| `haproxy_use_ppa` | Ubuntu always installs from `ppa:vbernat/haproxy-<version>`. |
| `haproxy_additional_packages` | Install extra packages from the playbook. |
| `haproxy_restart_handler_state` | HAProxy is restarted when its file changes (template mode) or reloaded by dataplaneapi (API mode). |
| `haproxy_global_nbproc` | Removed from HAProxy in 2.5. |
| `service_default_state`, `service_default_enabled` | See the behaviour change on service state below. |

## Changed defaults

| Variable | sol1.haproxy | sol1.haproxy_dpa | Effect |
| --- | --- | --- | --- |
| `haproxy_version` | `3.0` (`3.2` on Debian 13) | `3.2` everywhere | A host on 3.0 is upgraded on the first run. Pin `haproxy_version: '3.0'` to avoid that. |
| `haproxy_global_crt_base` | `/etc/ssl/private` | `/etc/haproxy/certs` | Relative `crt` paths now resolve under `/etc/haproxy/certs`. Absolute paths are unaffected. |
| `certificates` destination | `/etc/ssl/private/<name>`, `root:root` `0744` | `/etc/haproxy/certs/<name>`, `haproxy:haproxy` `0640` | Existing files in `/etc/ssl/private` are left where they are. Update `crt` parameters that pointed there, or set `haproxy_certs_dir: /etc/ssl/private`. |
| `haproxy_global_stats.sockets` | `/run/haproxy/admin.sock`, no params | same path with `mode 660`, `level admin` (`/var/lib/haproxy/stats` on EL) | Socket file permissions change. |
| `haproxy_defaults_errorfile` | 400, 403, 408, 500, 502, 503, 504 | 403, 503, 504 | The role now ships and copies its own pages for the codes in the list, and only those three exist in its `files/`. If you relied on the others, add `errorfile 400 /etc/haproxy/errors/400.http` lines to `haproxy_defaults_raw_options`; the Debian package still installs its pages in `/etc/haproxy/errors/`. |

## Behaviour changes

* **Named defaults.** The role renders `defaults ansible_managed` and `from
  ansible_managed` on every proxy. This needs HAProxy 2.4 or newer. Set
  `haproxy_defaults_name: ''` on older versions.
* **Service state.** `sol1.haproxy` ended every run by starting and enabling HAProxy. In
  template mode this role only restarts HAProxy when the file changes; in API mode it
  starts and enables both `haproxy` and `dataplaneapi` before talking to the API. If you
  need template mode to guarantee a running service, add a `systemd` task to the
  playbook.
* **Legacy keywords.** `bind_process`, `reqadd`, `rspadd`, `reqdel`, `reqrep` and
  friends still render but HAProxy 2.1+ rejects them. They would already have failed
  with `sol1.haproxy` on the same HAProxy version; this is only a reminder to convert
  them to `http_request` / `http_response` before switching.
* **Validation failures.** Template mode validates with `haproxy -f <file> -c` before
  writing, as before. In API mode dataplaneapi validates and reverts on failure; the
  rendered file is kept at `/etc/haproxy/haproxy.cfg.ansible` for inspection. See
  [troubleshooting.md](troubleshooting.md).

## Moving an existing host

1. Change the role in the playbook (or add `sol1.haproxy_dpa` to
   `roles/requirements.yml` and reference it). Leave
   `haproxy_dataplaneapi_enabled` off. Run the play. The result is a templated
   `haproxy.cfg` from the same dataset; review the diff Ansible prints, which will show
   the named defaults and any changed default values from the table above.
2. Fix anything the diff or validation flags: certificate paths, missing error pages,
   legacy keywords.
3. Add `haproxy_dataplaneapi_enabled: true` and `dataplaneapi_haproxy_password`, and
   make sure `haproxy_global_stats.sockets` has an entry. Run the play. This run
   replaces `haproxy.cfg` with the bootstrap file, installs and starts dataplaneapi,
   then pushes the full dataset through the API. HAProxy is restarted once (for the
   bootstrap file) and reloaded once (for the push).
4. Run the play a second time and confirm the sync step reports `in_sync: true` with
   nothing to create, delete or modify.

From then on, hand edits to `haproxy.cfg` are overwritten by the next run. Changes go
in inventory.

## Going back

Set `haproxy_dataplaneapi_enabled: false` and run the play. The marker is removed and
`haproxy.cfg` is templated directly again. Then switch the playbook back to
`sol1.haproxy` if required; the dataset needs no changes beyond the table of removed and
renamed variables above.

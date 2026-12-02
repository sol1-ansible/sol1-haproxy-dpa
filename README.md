# sol1.haproxy_dpa

Ansible role that installs HAProxy and manages its configuration from inventory data.
It is the successor to `sol1.haproxy` and accepts the same `haproxy_*` variables, with
one addition: the configuration can be owned by the
[HAProxy Data Plane API](https://github.com/haproxytech/dataplaneapi) instead of a
templated file.

The role has two modes, selected by `haproxy_dataplaneapi_enabled`:

| Mode | `haproxy_dataplaneapi_enabled` | What the role does on every run |
| --- | --- | --- |
| Data Plane API (default) | `true` | Bootstraps HAProxy and dataplaneapi once, then renders the desired config, diffs it against what dataplaneapi reports as live, and pushes the difference through the API as a single version-checked change that dataplaneapi validates and reloads. |
| Template | `false` | Renders `haproxy.cfg` from the variables, validates it with `haproxy -c`, restarts HAProxy when it changed. Same behaviour as `sol1.haproxy`. |

## Requirements

* Ansible 2.15 or newer on the controller.
* Debian 12/13, Ubuntu 22.04/24.04 or EL 9 on the target. On Debian and Ubuntu the
  requested HAProxy version is installed from the haproxy.debian.net backports repository
  or the vbernat PPA. On EL the distribution package is used.
* HAProxy 2.4 or newer is assumed for the named `defaults` section the role renders
  (`haproxy_defaults_name`). The default `haproxy_version` is `3.2`.
* Data Plane API mode needs `dataplaneapi_haproxy_password` set and at least one stats
  socket in `haproxy_global_stats` (the role asserts both before it starts).

## Quick start

`roles/requirements.yml`:

```yaml
- name: sol1.haproxy_dpa
  src: git+https://github.com/sol1-ansible/sol1-haproxy-dpa.git
  version: main
```

Playbook:

```yaml
- hosts: "{{ target }}"
  roles:
    - sol1.haproxy_dpa
```

Minimal host_vars for an HTTPS reverse proxy owned by the Data Plane API:

```yaml
haproxy_dataplaneapi_enabled: true
dataplaneapi_haproxy_password: "{{ vault_dataplaneapi_password }}"

haproxy_global_stats:
  sockets:
    - listen: /run/haproxy-admin.sock
      param: [mode 0666, level admin, user haproxy, group haproxy]

haproxy_frontend:
  - name: web
    mode: http
    bind:
      - listen: '0.0.0.0:80'
      - listen: '0.0.0.0:443'
        param: [ssl, 'crt /etc/haproxy/certs/']
    http_request:
      - action: redirect
        param: 'scheme https if !{ ssl_fc }'
    acl:
      - string: 'host_app hdr(Host) -i app.example.com'
    use_backend:
      - app if host_app
    default_backend: denied

haproxy_backend:
  - name: app
    mode: http
    server:
      - name: app1
        listen: '127.0.0.1:8080'
        param: [check]
  - name: denied
    mode: http
    errorfile:
      - code: 403
        file: /etc/haproxy/errors/403.http
```

Set `haproxy_dataplaneapi_enabled` to `false` and the same variables produce a templated `haproxy.cfg` instead.

## Documentation

* [Variables](docs/variables.md): every variable the role reads, with defaults.
* [Data Plane API mode](docs/dataplaneapi.md): bootstrap, the ownership marker, how a run
  decides what to push, reloads and re-bootstrapping.
* [Examples](docs/examples.md): complete host_vars for common setups.
* [Migrating from sol1.haproxy](docs/migration.md): what is compatible, what changed and
  how to move an existing host over.
* [Troubleshooting](docs/troubleshooting.md): where the rendered config lives, how to
  validate it, and what the common failures mean.

## Role layout

```
tasks/preflight.yml            works out what to install and who owns haproxy.cfg
tasks/install/                 package install, base haproxy.cfg, dataplaneapi install and config
tasks/manage/manage_config.yml reads the live config from the API
tasks/manage/sync_config.yml   renders the desired config, diffs it and pushes the change
templates/haproxy/             one template per haproxy.cfg section
templates/dataplaneapi/        dataplaneapi.yml
filter_plugins/                haproxy_cfg_diff, the section-level diff used by sync
```

## License

MIT. See [LICENSE.txt](LICENSE.txt).

## Feedback

Issues and pull requests are welcome on the
[sol1-ansible GitHub organisation](https://github.com/sol1-ansible).

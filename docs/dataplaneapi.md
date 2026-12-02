# Data Plane API mode

With `haproxy_dataplaneapi_enabled: true` or left unset the role stops writing `haproxy.cfg` itself.
HAProxy's configuration is owned by the
[HAProxy Data Plane API](https://github.com/haproxytech/dataplaneapi) (dataplaneapi),
and Ansible talks to that API to make changes. The dataset in inventory stays the
source of truth; the API is the mechanism that applies it with validation, versioning
and a controlled reload.

## Why

* dataplaneapi validates every change before it writes it and reloads HAProxy itself,
  so a bad dataset never replaces a working file.
* Every change is versioned. The role pushes with the version it read, so two
  concurrent writers cannot silently overwrite each other.
* Other tooling (dashboards, ACME clients, automation) can use the same API on the same
  host without fighting Ansible for the file.

## Files on the host

| Path | Written by | Purpose |
| --- | --- | --- |
| `/etc/haproxy/haproxy.cfg` | dataplaneapi | The live configuration HAProxy runs from. Do not edit it by hand. |
| `/etc/haproxy/haproxy.cfg.ansible` | the role, every run | The desired configuration rendered from inventory. Not used by HAProxy. Kept on reload failure so you can validate and diff it. |
| `/etc/haproxy/.dpa` | the role, once | Ownership marker. Its presence tells later runs that dataplaneapi owns `haproxy.cfg`. |
| `/etc/haproxy/transactions/` | dataplaneapi | In-flight transactions and config backups. |
| `/etc/dataplaneapi/dataplaneapi.yml` | the role | dataplaneapi's own configuration. |

## What a run does

### 1. Preflight (`tasks/preflight.yml`)

* Installs `python3-apt` and `python3-debian` on Debian family hosts.
* Checks for the `.dpa` marker and gathers package facts.
* Sets three facts that drive the rest of the run:
  * `_haproxy_install_required`: installed HAProxy does not match `haproxy_version`.
  * `_dataplaneapi_install_required`: installed dataplaneapi does not match
    `dataplaneapi_version`.
  * `_haproxy_cfg_managed_by_dpa`: API mode is on, the marker exists and
    `haproxy_dataplaneapi_rebootstrap` is off.
* Asserts `dataplaneapi_haproxy_password` is set and `haproxy_global_stats` has at least
  one socket. The stats socket is dataplaneapi's runtime API, and it is also the only
  listener in the bootstrap file, so HAProxy will not start without it.

### 2. Bootstrap (`tasks/install/`)

Runs when something needs installing or when dataplaneapi does not own the file yet.

* Installs HAProxy from the version-specific repository.
* Creates the directories, writes `certificates`, the error pages and
  `haproxy_acl_files`.
* Writes a **bootstrap** `haproxy.cfg` that contains only the `global` section and the
  userlists (including the one dataplaneapi authenticates against). Nothing else: no
  defaults, no frontends, no backends. It is validated with `haproxy -c` before it is
  written and HAProxy is restarted if it changed.
* Downloads and installs the dataplaneapi package from GitHub, writes
  `dataplaneapi.yml`, restarts dataplaneapi and waits for `GET /v3/info` to answer.
* Writes the `.dpa` marker and sets `_haproxy_cfg_managed_by_dpa` so the same run
  continues into the manage and sync steps. A fresh host therefore ends its first run
  with the full configuration applied, not just the bootstrap.

Later runs skip this step entirely unless a version changes or the marker is missing.
That also means changes to `dataplaneapi_*` variables (port, password, log level) are
only applied on a run where `haproxy_dataplaneapi_rebootstrap` is `true`.

### 3. Read the live config (`tasks/manage/manage_config.yml`)

* Makes sure `haproxy` and `dataplaneapi` are started and enabled.
* Writes `haproxy_acl_files`, since map files are outside the API's scope.
* Reads the current configuration version, the raw `haproxy.cfg` text, and the
  `defaults`, `resolvers`, `frontends` and `backends` sections from the API into
  `_dpa_current_config`, and prints a summary.

### 4. Sync (`tasks/manage/sync_config.yml`)

* Renders the complete desired configuration to `haproxy.cfg.ansible`.
* Compares it with the live text using the `haproxy_cfg_diff` filter and prints what
  would be created, deleted or modified, section by section.
* If anything differs, POSTs the rendered file to
  `/v3/services/haproxy/configuration/raw?version=<live version>`. dataplaneapi
  validates it, writes it and schedules a reload.
* Waits for the reload to finish and fails the play with dataplaneapi's reload output if
  it did not succeed.
* Reads the live config back and asserts it now matches the dataset.

Reload results are kept by dataplaneapi and can be listed at
`GET /v3/services/haproxy/reloads`.

## The diff filter

`filter_plugins/haproxy_cfg_diff.py` compares two `haproxy.cfg` texts section by section
rather than byte for byte, because dataplaneapi reorders keywords and adds its own header
comments when it rewrites the file. Normalisation rules:

* Comments and blank lines are dropped, whitespace is collapsed.
* Sections are keyed by `<type> <name>`. `global` has no name. A bare `defaults` and
  `defaults unnamed_defaults_<n>` compare equal; any other defaults name is part of the
  key.
* `from <name>` on a section header is kept as a line of that section so a change of
  defaults inheritance is detected, unless it refers to `unnamed_defaults_<n>`.
* Lines inside a section are compared as a multiset, so order does not matter but
  duplicates do.
* Keywords dataplaneapi rewrites in its own canonical form are normalised first:
  the options after the name on a `cookie` line are sorted (HAProxy accepts them in
  any order), and `deny_status`/`status` is dropped from an `http-request deny` or
  `http-response deny` that has an `errorfile`, because HAProxy takes the status from
  the file and ignores it anyway. Add to `_normalise_line` in the filter when
  dataplaneapi rewrites something else.

The filter output is printed by the sync task on every run, which is the quickest way to
see why a host is or is not in sync.

## The named defaults section

The role renders `defaults ansible_managed` and adds `from ansible_managed` to every
frontend, backend and listen. HAProxy applies the most recent `defaults` section to the
proxies that follow it whether or not it has a name, so this is not required for
correctness. It is done because dataplaneapi needs a name for every defaults section
and would otherwise invent `unnamed_defaults_1`, and because an explicit `from` makes the
inheritance obvious when reading the file or the API output. Change the name with
`haproxy_defaults_name`.

## Re-bootstrapping

Set `haproxy_dataplaneapi_rebootstrap: true` for one run when you need the role to write
`haproxy.cfg` directly again. Typical reasons:

* Rotating `dataplaneapi_haproxy_password` (the userlist lives in the bootstrap file).
* Changing `dataplaneapi_*` settings such as the port or log target.
* Recovering a host whose `haproxy.cfg` was hand-edited or corrupted.

The run writes the bootstrap file, restarts HAProxy and dataplaneapi, and then pushes
the full dataset through the API as usual. Anything that was added to the configuration
through the API by other tooling and is not in inventory is lost. Remove the variable
afterwards or every run will do this.

## Turning the API mode off

Set `haproxy_dataplaneapi_enabled: false`. The next run removes the `.dpa` marker and
templates the full `haproxy.cfg` directly. The dataplaneapi package and service are left
in place; stop and remove them yourself if they are no longer wanted.

## Security notes

* The API listens on `127.0.0.1:5555` over plain HTTP by default, and the role talks to
  it from the target host, so nothing leaves the machine. If you expose it, set
  `dataplaneapi_scheme` and front it with TLS.
* The API password is stored in `haproxy.cfg` as `insecure-password` because
  dataplaneapi authenticates against the HAProxy userlist. Keep the file's permissions
  as the role sets them and keep the password in Vault.
* The role builds the `Authorization` header itself instead of using the `uri` module's
  `url_password`, so Ansible does not mask the password string everywhere it appears in
  task output. The password is still never printed by the role.

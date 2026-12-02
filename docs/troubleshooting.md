# Troubleshooting

## Start here

On the host:

```
systemctl status haproxy dataplaneapi --no-pager -l
haproxy -Ws -f /etc/haproxy/haproxy.cfg.ansible -c
haproxy -Ws -f /etc/haproxy/haproxy.cfg -c
curl -s -u dataplaneapi:<password> http://127.0.0.1:5555/v3/services/haproxy/reloads
```

The second command validates the configuration Ansible wants to apply, using exactly
the check the systemd unit runs on reload. Its output is HAProxy's own error message,
which is far more specific than anything the API returns. The third validates what is
live. The last lists recent reloads with their status and output.

`haproxy.cfg.ansible` is never read by HAProxy or dataplaneapi. It is only the rendered
dataset, kept on the host so you can inspect it. See
[dataplaneapi.md](dataplaneapi.md#files-on-the-host).

## Common failures

### `haproxy.service is not active, cannot reload.`

dataplaneapi's reload response when HAProxy was already stopped. dataplaneapi only ever
runs `systemctl reload haproxy`; it never starts or restarts the service. The role's
manage step now starts both services before touching the API, so if you still see this
the start itself failed. Check `journalctl -u haproxy` for the real reason, usually a
port already in use or a certificate HAProxy cannot read.

### `Job for haproxy.service failed.`

The reload ran but the systemd unit's `ExecReload` validation rejected the file. Run
the validate command above on `haproxy.cfg.ansible` to see the error. A typical one:

```
[ALERT] Proxy 'web': unable to find required use_backend: 'app'.
```

which means a frontend references a backend that is not defined in `haproxy_backend`.
After a failed reload dataplaneapi reverts `haproxy.cfg` to the last version that
worked, and the role fails the play with the reload output. Fix the dataset and run
again; the role will re-push the whole difference.

### `dataplaneapi needs dataplaneapi_haproxy_password set and at least one stats socket`

The preflight assertion. Set `dataplaneapi_haproxy_password` (ideally from Vault) and
make sure `haproxy_global_stats.sockets` has at least one entry. The stats socket is the
only listener in the bootstrap `haproxy.cfg`; without it HAProxy will not start.

### Wait for dataplaneapi to be ready times out

dataplaneapi restarted but `GET /v3/info` never answered within a minute. On the host:

```
journalctl -u dataplaneapi -n 50 --no-pager
dataplaneapi -f /etc/dataplaneapi/dataplaneapi.yml
```

Running it in the foreground prints the startup error. The usual causes are a
`haproxy.cfg` it cannot parse, a stats socket path that does not exist, or the userlist
named in `dataplaneapi_haproxy_userlist` missing from `haproxy.cfg`.

### `live config still differs after the push`

The POST succeeded but what dataplaneapi wrote back does not match the dataset under
the diff filter. This happens when dataplaneapi normalises a keyword into a different
spelling (for example dropping a default value), so the rendered line and the live line
never compare equal. Read the assertion message: it names the section and the lines
that differ. Known rewrites (`cookie` option order, `deny_status` next to an
`errorfile`) are already normalised by the filter. For a new one, first check the
rewrite is behaviour-neutral with a throwaway HAProxy instance, then either adjust the
dataset to the spelling dataplaneapi writes or add a rule to `_normalise_line` in
`filter_plugins/haproxy_cfg_diff.py`.

### 409 Conflict on the push

The configuration version changed between the role reading it and pushing. Something
else wrote to the API during the run. Run the play again.

### Every run reports a change

The diff filter output printed by the sync task tells you which section keeps
differing. Usually it is a value dataplaneapi rewrites (see the previous item) or a
`raw_options` line that HAProxy reorders. Compare the section in
`haproxy.cfg.ansible` with the same section in `haproxy.cfg`.

### Changes to `dataplaneapi_*` variables are not applied

Once the `.dpa` marker exists the install and configure steps are skipped. Set
`haproxy_dataplaneapi_rebootstrap: true` for one run. See
[dataplaneapi.md](dataplaneapi.md#re-bootstrapping).

## Where the logs are

HAProxy logs through syslog (`log /dev/log local0`) and dataplaneapi logs to stdout, so
look in `journalctl -u dataplaneapi` and wherever rsyslog sends `local0`. If
`journalctl` reports no journal files, persistent journald is off on that host and only
rsyslog has history.

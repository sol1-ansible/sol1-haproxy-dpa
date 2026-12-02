# Examples

All examples are host_vars (or group_vars) consumed by a playbook that simply applies
the role:

```yaml
- hosts: "{{ target }}"
  roles:
    - sol1.haproxy_dpa
```

Every example works in both modes. Add the two lines below to hand ownership to the
Data Plane API, leave them out for a templated `haproxy.cfg`:

```yaml
haproxy_dataplaneapi_enabled: true
dataplaneapi_haproxy_password: "{{ vault_dataplaneapi_password }}"
```

## HTTPS reverse proxy with SNI routing

Several sites behind one address, certificates in a directory, Let's Encrypt HTTP-01
challenges passed to a local responder, everything else denied with a 403 page.

```yaml
haproxy_global_stats:
  sockets:
    - listen: /run/haproxy-admin.sock
      param:
        - mode 0666
        - level admin
        - user haproxy
        - group haproxy

certificates:
  - name: app.example.com.pem
    content: "{{ vault_app_example_com_pem }}"
  - name: shop.example.com.pem
    content: "{{ vault_shop_example_com_pem }}"

haproxy_frontend:
  - name: web
    mode: http
    bind:
      - listen: '0.0.0.0:80'
      - listen: '0.0.0.0:443'
        param:
          - ssl
          - 'crt /etc/haproxy/certs/'
    option:
      - forwardfor
    http_request:
      - action: redirect
        param: 'scheme https if !{ ssl_fc } !letsencrypt'
      - action: set-header
        param: 'X-Forwarded-Port %[dst_port]'
      - action: add-header
        param: 'X-Forwarded-Proto https'
        cond: 'if { dst_port 443 }'
    acl:
      - string: 'letsencrypt path_beg /.well-known/acme-challenge/'
      - string: 'host_app hdr(Host) -i app.example.com'
      - string: 'host_shop hdr(Host) -i shop.example.com'
    use_backend:
      - letsencrypt if letsencrypt
      - app if host_app
      - shop if host_shop
    default_backend: denied

haproxy_backend:
  - name: denied
    mode: http
    errorfile:
      - code: 403
        file: /etc/haproxy/errors/403.http

  - name: letsencrypt
    mode: http
    server:
      - name: certbot
        listen: '127.0.0.1:8888'

  - name: app
    description: application servers
    mode: http
    server:
      - name: app1
        listen: '10.0.0.11:8080'
        param: [check]
      - name: app2
        listen: '10.0.0.12:8080'
        param: [check]

  - name: shop
    mode: http
    server:
      - name: shop1
        listen: '127.0.0.1:3000'
        param:
          - check
          - 'ssl verify none'
```

Every backend named in `use_backend` or `default_backend` must exist in
`haproxy_backend`. HAProxy rejects the configuration otherwise.

## TCP proxy with health checks (listen)

```yaml
haproxy_listen:
  - name: redis
    description: Redis with failover
    mode: tcp
    bind:
      - listen: '127.0.0.1:6379'
    option:
      - tcplog
      - tcp-check
    tcp_check:
      - 'send PING\r\n'
      - 'expect string +PONG'
      - 'send QUIT\r\n'
      - 'expect string +OK'
    balance: roundrobin
    server:
      - name: redis-01
        listen: '10.0.0.21:6379'
        param: [check]
      - name: redis-02
        listen: '10.0.0.22:6379'
        param: [check, backup]
```

## Stats page

```yaml
haproxy_listen:
  - name: stats
    description: HAProxy statistics
    mode: http
    bind:
      - listen: '10.0.0.5:1936'
    stats:
      enable: true
      uri: /
      refresh: 5s
      options:
        - hide-version
        - show-node
      admin: if LOCALHOST
      auth:
        - user: admin
          passwd: "{{ vault_haproxy_stats_password }}"
```

## Map files and ACL lists

`haproxy_acl_files` writes files HAProxy reads with `map_*` converters or `-f` ACLs.
Give a `name` for the default `/etc/haproxy/acls/` directory or `dest` for an absolute
path.

```yaml
haproxy_acl_files:
  - name: hosts.map
    content:
      - 'app.example.com app'
      - 'shop.example.com shop'
  - dest: /etc/haproxy/acls/office-ips.lst
    content:
      - '203.0.113.0/24'
      - '198.51.100.7'

haproxy_frontend:
  - name: web
    mode: http
    bind:
      - listen: '0.0.0.0:80'
    acl:
      - string: 'from_office src -f /etc/haproxy/acls/office-ips.lst'
    http_request:
      - action: deny
        cond: 'if !from_office'
    use_backend: '%[req.hdr(host),lower,map(/etc/haproxy/acls/hosts.map,denied)]'
```

## DNS resolvers and server templates

```yaml
haproxy_resolvers:
  - name: internal
    nameservers:
      - name: dns1
        listen: '10.0.0.2:53'
      - name: dns2
        listen: '10.0.0.3:53'
    resolve_retries: 3
    hold:
      valid: 10s
      nx: 30s
    timeout:
      resolve: 1s
      retry: 1s

haproxy_backend:
  - name: api
    mode: http
    server_template:
      name: api
      num: 1-5
      fqdn: api.service.consul
      port: 8080
      param:
        - check
        - resolvers internal
        - init-addr none
```

## Userlists and basic auth

```yaml
haproxy_userlists:
  - name: admins
    groups: [ops]
    users:
      - name: alice
        password: '$6$gLMr0TwOYURPhpXh$onP.5aHZGPE3xufyF8U0/wEKHMz71ECFBx4.uiO7t2ypgyvXS6MNFKHTo16qLttYJYObb0WbXyDmoNRsO4jtq.'
        groups: [ops]
      - name: bob
        insecure_password: "{{ vault_bob_password }}"

haproxy_frontend:
  - name: admin
    mode: http
    bind:
      - listen: '0.0.0.0:8443'
        param: [ssl, 'crt /etc/haproxy/certs/admin.pem']
    acl:
      - string: 'auth_ok http_auth(admins)'
    http_request:
      - action: auth
        cond: 'unless auth_ok'
    default_backend: admin_ui

haproxy_backend:
  - name: admin_ui
    mode: http
    server:
      - name: admin1
        listen: '127.0.0.1:9000'
```

In Data Plane API mode the role adds its own `dataplaneapi` userlist alongside yours. If
you want to control that list yourself, define one with the same name as
`dataplaneapi_haproxy_userlist` and include the API user in it.

## Global tuning and raw lines

```yaml
haproxy_global_maxconn: 20000
haproxy_global_nbthread: 4
haproxy_global_tune:
  - key: ssl.default-dh-param
    value: 2048
haproxy_global_raw_options:
  - 'server-state-file /var/lib/haproxy/state'

haproxy_defaults_raw_options:
  - 'load-server-state-from-file global'
haproxy_defaults_timeout:
  - type: connect
    timeout: 5s
  - type: client
    timeout: 1m
  - type: server
    timeout: 1m
  - type: http-request
    timeout: 10s
```

`raw_options` exists at every level (global, defaults, frontend, backend, listen) for
keywords the role does not model. Lines are rendered verbatim at the end of the section.

## Rotating the API password

```yaml
haproxy_dataplaneapi_rebootstrap: true
dataplaneapi_haproxy_password: "{{ vault_dataplaneapi_password_new }}"
```

Run once, then remove `haproxy_dataplaneapi_rebootstrap`. See
[dataplaneapi.md](dataplaneapi.md#re-bootstrapping).

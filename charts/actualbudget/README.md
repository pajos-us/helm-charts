# Actual Budget

Version 1.6.0 uses community-charts/actualbudget 1.9.6. The upstream
chart defaults to 26.11.0; this wrapper selects server 26.12.0.
Its optional sidecars.yaml profile pins server, HTTP API 26.12.1
(Actual SDK 26.12.0) and LiteLLM 1.113.4 by digest. The profile includes
an MCP schema compatibility patch and read-only Helm test.

## Deploy the profile

Use release name actualbudget in a dedicated namespace or one without
conflicting resource names. Supply Secret actualbudget-api-secrets with
key password matching the Actual server password. This profile shares
that credential with both sidecars; keep services private. For existing
Helm-managed Secrets retain the Secret in private site values. Never
commit secrets. Keep ingress and additionalIngresses in site.yaml.
Remove old inline sidecar lists and both inline ConfigMaps when migrating:
Helm replaces lists instead of merging entries.

```sh
helm repo add pajos-us https://pajos-us.github.io/helm-charts
helm repo update pajos-us
helm pull pajos-us/actualbudget --version 1.6.0 --untar
helm upgrade --install actualbudget ./actualbudget -n automation \
  --reset-values -f actualbudget/sidecars.yaml -f site.yaml \
  --set-string "actualbudget.extraContainers[0].env[6].value=${SWAGGER_HOST:?}" \
  --wait --rollback-on-failure --timeout 6m
helm test actualbudget -n automation --logs
```

Use Helm 4 for these commands. Set SWAGGER_HOST to the API hostname.
Omit the override for localhost. Without the profile the chart runs the
server only. The Recreate strategy causes downtime. Back up all of /data,
including .migrate, before upgrades. Helm rollback does not restore data.

## Release checklist

1. Verify API SDK compatibility, refresh image digests, bump Chart.yaml,
   run helm dependency update and commit Chart.lock and the vendored archive.
   Register the community-charts repository first, as in the release workflow.
2. Lint both profiles, compare rendered resources with the installed release
   and test new images against an isolated data copy.
3. Push to master, wait for Release Charts and verify the package checksum
   against the published index before deploying.
4. Run helm test and confirm pod readiness, storage and application access.

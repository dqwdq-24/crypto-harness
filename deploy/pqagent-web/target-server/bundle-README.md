# PQAgent target-server transfer bundle

This directory contains model credentials and a compressed container image.
Keep it mode `0700`, transfer it only through an authenticated encrypted
channel, and do not paste checksums, archive listings, or command output that
could expose credentials into shared logs.

On the target host, copy the bundle to a protected root-owned directory, then:

```sh
cd /root/pqagent-bundle
scripts/import-bundle.sh --bundle "$PWD" --verify-only
sudo scripts/import-bundle.sh --bundle "$PWD"
```

The import checks Docker data-root free space before loading the image. On the
planned server `/data` is the Docker filesystem and must first have at least
25 GiB free; the import does not resize storage or change `DockerRootDir`.

After import, use the installed commands:

```sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/start.sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/status.sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/verify.sh
```

Do not run the nginx cutover or pause `new_webui` until the phase is approved.
See `deploy/pqagent-web/target-server/README.md` in the repository for the full
runbook and rollback procedure.

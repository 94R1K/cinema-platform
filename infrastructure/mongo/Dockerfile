# syntax=docker/dockerfile:1

FROM mongo:9.0.9

RUN <<'EOF'
set -eu

awk '
{
    print
}

/^[[:space:]]*_mongod_hack_ensure_no_arg_val --replSet[[:space:]]/ {
    print "\t\t\t_mongod_hack_ensure_no_arg --configsvr \"${mongodHackedArgs[@]}\""
    print "\t\t\t_mongod_hack_ensure_no_arg --shardsvr \"${mongodHackedArgs[@]}\""
    print "\t\t\t_mongod_hack_ensure_arg_val --dbpath \"$(_dbPath \"$@\")\" \"${mongodHackedArgs[@]}\""
    patched++
}

END {
    if (patched != 1) {
        print "ERROR: expected exactly one replSet initialization hook, found " patched > "/dev/stderr"
        exit 1
    }
}
' /usr/local/bin/docker-entrypoint.sh > /tmp/docker-entrypoint.sh

mv /tmp/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
chmod 0755 /usr/local/bin/docker-entrypoint.sh
EOF

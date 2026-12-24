#!/bin/sh
exec docker run --rm ${BLOOD_TTY:-} --network host -e HOME=/h -v "${BLOOD_TOY_HOME:-$HOME/.cache/blood-toy}:/h" -v "$PWD:/w" -v /var/tmp/norm/bench:/bench -w /w blood-toy "$@"

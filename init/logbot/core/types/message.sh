#!/bin/bash
#
# Copyright (C) 2020 by UsergeTeam@Github, < https://github.com/UsergeTeam >.
#
# Editado por fnixdev

Message() {
    # Sem process substitution (<(...)): systems without /dev/fd quebram.
    local tmp
    tmp=$(mktemp) || return 1
    sed "s/_Message/$1/g" init/logbot/core/types/messageClass.sh > "$tmp"
    . "$tmp"
    rm -f "$tmp"
}

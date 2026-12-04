#!/usr/bin/env bash
# Из корня проекта: source /opt/includes/scripts/documentation_version.sh devel
# Затем выполняется обычная команда MkDocs. Подпись передаётся через !ENV.

documentation_version_init() {
    local docs_type="${1:-local}" docs_version docs_label docs_stamp docs_revision docs_status
    case "$docs_type" in
        release|beta|devel|source|local) ;;
        *) echo "Неизвестный тип сборки документации: $docs_type" >&2; return 1 ;;
    esac
    docs_version=$(tr -d '\r\n' < .version) || return 1
    if [[ ! "$docs_version" =~ ^[[:alnum:]][[:alnum:]._+-]*$ ]]; then
        echo "Некорректная версия в .version" >&2
        return 1
    fi
    docs_label="Версия $docs_version · $docs_type"
    case "$docs_type" in
        devel|source|local)
            docs_stamp=$(date -u '+%Y%m%d-%H%M%SZ') || return 1
            docs_label+=" · $docs_stamp"
            if docs_revision=$(git rev-parse --short=8 HEAD 2>/dev/null); then
                docs_label+=" · $docs_revision"
                if docs_status=$(git status --porcelain --untracked-files=normal 2>/dev/null); then
                    [[ -z "$docs_status" ]] || docs_label+=" · dirty"
                fi
            else
                docs_label+=" · без Git"
            fi
            ;;
    esac
    export DOCS_BUILD_TYPE="$docs_type"
    export DOCS_VERSION_LABEL="$docs_label"
    export DOCS_PDF_SUBTITLE="Руководство | $docs_label"
}

documentation_version_init "$@"

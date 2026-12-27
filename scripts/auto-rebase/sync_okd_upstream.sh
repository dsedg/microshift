#!/usr/bin/env bash
set -euo pipefail

releases_file=${1:?Usage: sync_okd_upstream.sh releases.json}
: "${DEFAULT_BRANCH:?DEFAULT_BRANCH must be set}"
: "${GH_TOKEN:?GH_TOKEN must be set}"

upstream_url=https://github.com/openshift/microshift.git
if git config --get remote.microshift-upstream.url >/dev/null; then
    [[ $(git config --get remote.microshift-upstream.url) == "${upstream_url}" ]] || {
        echo "Unexpected microshift-upstream remote URL" >&2
        exit 1
    }
else
    git remote add microshift-upstream "${upstream_url}"
fi

minors=$(jq -er '.[].name | capture("^5\\.(?<minor>[0-9]+)\\.") | .minor' \
    "${releases_file}" | sort -nu)
git fetch --no-tags origin "refs/heads/${DEFAULT_BRANCH}:refs/remotes/origin/${DEFAULT_BRANCH}"

while IFS= read -r minor; do
    branch="release-5.${minor}"
    sync_branch="automation/sync-${branch}"
    git fetch --no-tags microshift-upstream \
        "refs/heads/${branch}:refs/remotes/microshift-upstream/${branch}"

    remote_branch=$(git ls-remote --heads origin "refs/heads/${branch}")
    if [[ -n "${remote_branch}" ]]; then
        git fetch --no-tags origin "refs/heads/${branch}:refs/remotes/origin/${branch}"
    else
        git push origin "refs/remotes/origin/${DEFAULT_BRANCH}:refs/heads/${branch}"
        git fetch --no-tags origin "refs/heads/${branch}:refs/remotes/origin/${branch}"
    fi

    if git merge-base --is-ancestor "refs/remotes/microshift-upstream/${branch}" \
        "refs/remotes/origin/${branch}"; then
        echo "${branch} already contains the upstream commit"
        continue
    fi

    git push origin "refs/remotes/microshift-upstream/${branch}:refs/heads/${sync_branch}"
    existing=$(gh pr list --state open --base "${branch}" --head "${sync_branch}" \
        --json number --jq '.[0].number // empty')
    if [[ -z "${existing}" ]]; then
        gh pr create --base "${branch}" --head "${sync_branch}" \
            --title "Sync upstream ${branch}" \
            --body "Updates ${branch} from openshift/microshift. @dsedg please review and resolve any conflicts."
    else
        echo "Updated upstream sync pull request #${existing}"
    fi
done <<< "${minors}"

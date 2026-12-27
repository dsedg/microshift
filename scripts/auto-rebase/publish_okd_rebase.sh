#!/usr/bin/env bash
set -euo pipefail

version=${1:?Usage: publish_okd_rebase.sh VERSION AMD64_IMAGE ARM64_IMAGE}
amd64=${2:?Missing amd64 release image}
arm64=${3:?Missing arm64 release image}
[[ $# == 3 && ${version} =~ ^5\.[0-9]+\.[0-9]+-okd-scos\.[0-9]+$ ]] || {
    echo "Invalid OKD release version" >&2
    exit 1
}

ref="okd-${version}"
minor=${version#5.}
minor=${minor%%.*}
base="release-5.${minor}"
[[ -z $(git status --porcelain) ]] || {
    echo "Working tree must be clean" >&2
    exit 1
}
git fetch --no-tags origin "refs/heads/${base}:refs/remotes/origin/${base}"
git fetch --no-tags https://github.com/openshift/microshift.git "refs/heads/${base}"
git merge-base --is-ancestor FETCH_HEAD "refs/remotes/origin/${base}" || {
    echo "${base} must contain the current upstream branch before rebasing" >&2
    exit 1
}

existing=$(git ls-remote origin "refs/heads/${ref}" "refs/tags/${ref}")
if [[ -n ${existing} ]]; then
    branch_sha=$(printf '%s\n' "${existing}" | awk -v ref="refs/heads/${ref}" '$2 == ref { print $1 }')
    tag_sha=$(printf '%s\n' "${existing}" | awk -v ref="refs/tags/${ref}" '$2 == ref { print $1 }')
    if [[ -n ${branch_sha} && ${branch_sha} == "${tag_sha}" ]]; then
        echo "${ref} already exists at ${tag_sha}"
        exit 0
    fi
    echo "${ref} already exists incompletely or points to different commits; refusing to overwrite it" >&2
    exit 1
fi

git switch --detach "refs/remotes/origin/${base}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
PULL_BASE_REF="${base}" bash scripts/auto-rebase/rebase.sh to "${amd64}" "${arm64}"
[[ -z $(git status --porcelain) ]] || {
    echo "Rebase left uncommitted changes; refusing to publish" >&2
    exit 1
}
kube_minor=$(awk -F= '$1 == "KUBE_GIT_MINOR" { print $2 }' Makefile.kube_git.var)
[[ ${kube_minor} =~ ^[0-9]+$ ]] || {
    echo "Invalid Kubernetes minor version: ${kube_minor}" >&2
    exit 1
}
grep -qE '^%global fedora_kubernetes_minor [0-9]+$' packaging/rpm/microshift.spec || {
    echo "Fedora Kubernetes dependency macro is missing" >&2
    exit 1
}
sed -i "s/^%global fedora_kubernetes_minor [0-9]*$/%global fedora_kubernetes_minor ${kube_minor}/" packaging/rpm/microshift.spec
if ! git diff --quiet -- packaging/rpm/microshift.spec; then
    git add packaging/rpm/microshift.spec
    git commit -m "Update Fedora Kubernetes dependencies" \
        -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
fi
git merge-base --is-ancestor "refs/remotes/origin/${base}" HEAD || {
    echo "Rebase did not preserve the release branch" >&2
    exit 1
}
git push --atomic origin "HEAD:refs/heads/${ref}" "HEAD:refs/tags/${ref}"

# MicroShift

MicroShift is a project that optimizes OpenShift Kubernetes for small
form factor and edge computing.

Edge devices deployed out in the field pose very different operational,
environmental, and business challenges from those of cloud computing.
These motivate different engineering trade-offs for Kubernetes at the
far edge than for cloud or near-edge scenarios.

MicroShift design goals cater to this:
- make frugal use of system resources (CPU, memory, network, storage, etc.)
- tolerate severe networking constraints
- update securely, safely, speedily, and seamlessly (without disrupting workloads)
- build on and integrate cleanly with edge-optimized operating systems like RHEL for Edge
- provide a consistent development and management experience with standard OpenShift

These properties should also make MicroShift a great tool for other use cases
such as Kubernetes applications development on resource-constrained systems,
scale testing, and provisioning of lightweight Kubernetes control planes.

## System Requirements
To run MicroShift, the minimum system requirements are:

- x86_64 or aarch64 CPU architecture
- Red Hat Enterprise Linux 9 with Extended Update Support (9.2 or later)
- 2 CPU cores
- 2GB of RAM
- 2GB of free system root storage for MicroShift and its container images

> The system requirements also include resources for the operating system unless explicitly mentioned otherwise.

Depending on user workload requirements, it may be necessary to add more resources i.e. CPU and RAM for better
performance, disk space in a root partition for container images, an LVM group for container storage, etc.

## Deploying MicroShift on Edge Devices
For production deployments, MicroShift can be run on bare metal hardware or hypervisors supported and certified for the Red Hat Enterprise Linux 9 operating system.

- [Edge systems certified for Red Hat Enterprise Linux](https://catalog.redhat.com/hardware/search?c_catalog_channel=Edge%20System&p=1)
- [Hypervisors certified for Red Hat Enterprise Linux](https://access.redhat.com/solutions/certified-hypervisors)

## User Documentation
To install, configure and run MicroShift, refer to the documentation in the
[user](./docs/user/README.md) folder.

## Contributor Documentation
To build MicroShift from source and contribute to its development, refer to the
documentation in [contributor](./docs/contributor/README.md) folder.

## Community
Community build and CI sources managed at <https://github.com/microshift-io/microshift> and documentation sources are managed at <https://github.com/redhat-et/microshift-documentation> and published on <https://microshift.io>.

To get started with MicroShift, please refer to the [Getting Started](https://microshift.io/docs/getting-started/) section of the MicroShift [User Documentation](https://microshift.io/docs/user-documentation/).

For information about getting in touch with the MicroShift community, check our [community page](https://microshift.io/docs/community/).

## Fork disclaimer

This is an independent fork, not a Red Hat, OpenShift, or OKD project. It is
provided without support or warranty; use it at your own risk. The upstream
documentation and system requirements above do not describe Fedora support
provided by this fork.

The weekly OKD check follows accepted `5-scos-stable` releases: all even
minor versions and the newest odd minor version. It creates missing fork
`release-5.x` branches from this fork's default branch and opens pull requests
to merge upstream updates; review and merge those with a merge commit (not a
squash or rebase) before using the branch.
GitHub Actions must be allowed to create pull requests in repository settings.
The check also reports source-matched ARM64 nightly payloads for stable releases.
The ARM64 payloads are nightly builds, not stable releases. Matching checks
the MicroShift components in the OKD release payload; separately supplied
components such as LVMS are not checked.

After the upstream sync is merged, the weekly job rebases the corresponding
release branch and publishes a new branch and lightweight tag named
`okd-<OKD-version>` only if the rebase succeeds. Existing refs are never moved.
Each rebase updates the Fedora CRI-O, cri-tools and Kubernetes client package
requirements to match the Kubernetes minor version. On Fedora, Greenboot's
legacy helper functions use `kubectl` when `oc` is not installed; this does not
provide the `oc` command for other uses. The [OKD releases](https://github.com/okd-project/okd/releases)
provide separate Linux client downloads for amd64 and arm64.

Copr webhook configuration is manual: create an SCM package with auto-rebuild
enabled, then add its GitHub integration webhook with `application/json` and
the **Branch or tag creation** event. Since tags start with `okd-` instead of
the Copr package name, append the Copr package name to the webhook URL as
described in the [Copr webhook documentation](https://github.com/fedora-copr/copr/blob/main/doc/user_documentation.rst#webhooks).
An SCM source RPM build method must also be configured and verified before
this fork can be built in Copr; the webhook alone does not provide one.

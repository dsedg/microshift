import unittest

import okd_releases


def release(name, phase="Accepted"):
    return {"name": name, "phase": phase, "pullSpec": f"example/{name}"}


def payload(**commits):
    return {"references": {"spec": {"tags": [
        {"name": name, "annotations": {
            "io.openshift.build.source-location": "https://example.com/source",
            "io.openshift.build.commit.id": commit,
        }} for name, commit in commits.items()
    ]}}}


class ReleaseSelectionTests(unittest.TestCase):
    def test_select_latest_per_even_minor_and_latest_odd(self):
        tags = [
            release("5.0.0-okd-scos.9"), release("5.0.0-okd-scos.10"),
            release("5.1.0-okd-scos.1"), release("5.2.0-okd-scos.3"),
            release("5.3.0-okd-scos.1"), release("5.3.0-okd-scos.2", "Rejected"),
            release("5.4.0-okd-scos.ec.1"), release("4.22.0-okd-scos.1"),
        ]
        self.assertEqual(
            [item["name"] for item in okd_releases.supported_releases(tags)],
            ["5.0.0-okd-scos.10", "5.2.0-okd-scos.3", "5.3.0-okd-scos.1"],
        )

    def test_component_comparison_requires_matching_source_metadata(self):
        amd64 = payload(dns="abc", hyperkube="def")
        arm64 = payload(dns="abc", hyperkube="other")
        self.assertEqual(
            okd_releases.component_mismatches(amd64, arm64, {"dns", "hyperkube", "missing", "lvms_operator"}),
            ["hyperkube", "missing"],
        )

    def test_matches_promoted_cycle_and_component_revisions(self):
        stable = release("5.0.0-okd-scos.10")
        tags = [
            release("5.0.0-0.okd-scos-nightly-arm64-2026-12-01-195458"),
            release("5.0.0-0.okd-scos-nightly-arm64-2026-12-01-195500"),
            release("5.0.0-0.okd-scos-nightly-arm64-2026-12-02-195458"),
        ]

        def get(url):
            if url.endswith("/tags"):
                return {"tags": tags}
            return {"changeLogJson": {"to": {"promotedFrom":
                "example:5.0.0-0.okd-scos-nightly-2026-12-01-195455"}}}

        def inspect(pullspec):
            return payload(dns="wrong" if pullspec.endswith("195458") else "matching")

        self.assertEqual(
            okd_releases.match_arm64(stable, get, inspect, {"dns"}),
            tags[1]["pullSpec"],
        )
        with self.assertRaisesRegex(ValueError, "no ARM64 candidate matches"):
            okd_releases.match_arm64(stable, get, lambda _: payload(dns=""),
                                     {"dns"})

    def test_unavailable_build_cycle_is_an_error(self):
        def get(url):
            if url.endswith("/tags"):
                return {"tags": []}
            return {"changeLogJson": {"to": {"promotedFrom":
                "example:5.0.0-0.okd-scos-nightly-2026-12-01-195455"}}}

        with self.assertRaisesRegex(ValueError, "no accepted ARM64 nightly"):
            okd_releases.match_arm64(release("5.0.0-okd-scos.10"), get, required={"dns"})


if __name__ == "__main__":
    unittest.main()

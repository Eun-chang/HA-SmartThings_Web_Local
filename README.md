# SmartThings Web Local

Unofficial local extension of [HA-SmartThings_Web](https://github.com/1bobby-git/HA-SmartThings_Web), MIT licensed. Not affiliated with Samsung, SmartThings or the upstream developer.

Includes fixes for stale devices, TV on/off state, optional local fan speed/mode controls, rice cooker activity, TV input, volume, mute and play/pause. Existing Home Assistant domain `smartthings_web` is preserved. Original branding images are not redistributed.

## Local configuration (do not upload)

Optional device-specific features use `/config/smartthings_web_local.json` on Home Assistant only. Set up this file before replacing an existing personalized installation. Missing file means default generic behavior; do not store personal IDs, tokens or diagnostics in this repository. A synthetic example is provided below.

```json
{
  "tv_device": "dev_123",
  "tv_component": "identifier_example",
  "tv_input_capability": "identifier_example_input",
  "tv_remote_capability": "identifier_example_remote",
  "tv_volume_capability": "identifier_example_volume",
  "tv_mute_capability": "identifier_example_mute",
  "tv_source_labels": {"HDMI1": "Console"},
  "tv_source_arguments": {"Console": "HDMI1"},
  "fan_speeds": {"dev_456": 3}
}
```

Only configure validated catalog descriptors for your own devices. Optional tuner fallback needs `tv_tuner_entity` and `tv_tuner_label`; optional fan fallback requires `fan_fallback_device` and `fan_fallback_script` (script object ID). The fallback must already exist in HA. No Bridge app code is modified.

## Updating

GitHub Actions checks upstream stable releases daily and can be triggered manually. It downloads the official integration release asset, validates version and license, applies the patch using git, runs six isolated regression suites, compiles Python, and publishes a GitHub release only on success. Conflicts or changed license need manual review. The Bridge is updated separately from upstream. No automatic production installation: review each release and back up HA before updating. Mock tests cannot prove behavior on physical devices. GitHub may disable scheduled workflows in inactive public repositories; re-enable in Actions if needed.

Initial installation: create a public repo, commit the contents of this directory including .github, and run the workflow from the Actions tab. Wait for the first release. Add this repository as a HACS custom integration after removing the upstream HACS repository from HACS tracking (do not delete the HA integration entry). Back up `custom_components/smartthings_web`, place your local configuration file in /config, install the release, check configuration and restart HA. Verify live device functions and existing entity IDs. Never install two repos for the same domain concurrently.

## Maintenance

The original release is rebuilt from the release asset; patch conflicts deliberately stop publication. Rebase `patches/local.patch` onto the new upstream, run the regression suite, and retry. To run locally:
```sh
python tools/build.py path/to/smartthings-web-integration-1.8.97.tgz 1.8.97 /tmp/smartthings_web
```

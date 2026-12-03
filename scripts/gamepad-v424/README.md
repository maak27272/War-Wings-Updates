# Android gamepad enablement candidate v424

The verified v423 APK disables gamepad input on startup when the internal
`AllowUIGamePadInput` preference is absent. Its embedded `offline-config` resource
does not enable the feature afterwards. This build enables both defaults.

Run `python scripts/gamepad-v424/prepare_release.py --output output` with Python,
Java, `dnfile` and `dncil` installed. The builder downloads the pinned v423 base
and checksum-verified signing tool, changes only the two relevant managed
assemblies and the Android version name, and verifies the output signing
certificate against v423. It preserves the package, version code and resources.

The matching certificate is the existing public test certificate used by v423.
No repository signing secret is required or stored by this workflow.

The result is an optional prerelease for controller testing. Button and axis
mappings retain their existing definitions. Physical Bluetooth testing remains
required before claiming device compatibility or making the update mandatory.

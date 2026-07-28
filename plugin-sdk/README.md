# Yani AI Plugin SDK

The dependency-free SDK creates and validates declarative plugin packages. It
does not grant permissions or activate plugins; the Yani backend remains the
authority.

```bash
python -m yani_plugin_sdk.cli init ./my-plugin
python -m yani_plugin_sdk.cli validate ./my-plugin
python -m yani_plugin_sdk.cli test ./my-plugin
python -m yani_plugin_sdk.cli package ./my-plugin
python -m yani_plugin_sdk.cli inspect ./my-plugin
```

Publishing is intentionally disabled in this milestone. Executable plugins
must use the backend's isolated runtime and cannot import core internals.

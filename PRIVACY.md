# Privacy policy for the traceroot plugin

Last updated: 17 December 2026

This plugin reads data from your own traceroot project and returns it to the Dify app that asked for it.

## What the plugin handles

- **Your credentials.** The traceroot project API key and base URL that you enter. Dify stores them. The plugin sends the key only to that base URL, in the `Authorization` header.
- **Tool parameters.** The filters and IDs that a person or an agent passes to a tool, such as a trace name, a user ID or a signal ID. The plugin sends them to traceroot to run the request.
- **Data from your traceroot project.** Traces, signals and evaluation runs. Depending on what your application records, these can include personal data of your users, such as user IDs, session IDs, prompts and model answers. `list_traces` returns shortened inputs and outputs. `get_trace` returns the inputs and outputs of each step only when **Include inputs and outputs** is on.

## How the data is used

The plugin uses the data only to answer the tool call. It does not store or log it, does not collect analytics, and does not change anything in your traceroot project.

## Where the data goes

- **traceroot.** Requests go to `https://app.traceroot.ai`, or to the base URL you set if you host traceroot yourself. For traceroot Cloud, see the [traceroot privacy policy](https://traceroot.ai/privacy).
- **Dify.** Results go back to your Dify app. If the app passes them to a model or another tool, that provider receives them too. See the [Dify privacy policy](https://dify.ai/privacy).

The plugin sends data to no one else.

## Contact

founders@traceroot.ai

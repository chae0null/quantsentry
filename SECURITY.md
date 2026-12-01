# Security reporting

quantsentry is experimental research software. A no-signal result does not certify
model safety, and no supported production-security release is currently promised.

For a suspected vulnerability in the software (for example, unintended code
execution or disclosure of local files), do not publish sensitive reproduction
details in an issue or pull request. If GitHub displays **Report a vulnerability**
on this repository's Security page, use that private channel. Otherwise open an
issue titled **Request for a private security reporting channel**, without exploit
details or sensitive data, and wait for the maintainer to arrange a private channel.
The repository does not currently document a dedicated security email or response SLA.

Once a private channel is agreed, provide the affected commit/version, environment,
impact and a minimal benign reproduction. Never send access tokens, private user
prompts or private model weights.

Ordinary bugs, documentation problems, and non-sensitive detector false positives
or false negatives can use the bug-report issue template. Include the protocol,
versions and coverage; detector limitations alone do not imply a software exploit.

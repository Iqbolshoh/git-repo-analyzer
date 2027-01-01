# Security Policy

## Supported versions

Only the latest release receives fixes.

## Design

`git-repo-analyzer` only reads. It runs Git with argument lists (no shell), sets `GIT_OPTIONAL_LOCKS=0`, disables `core.fsmonitor`, the pager and terminal prompts, never contacts a remote, and redacts credentials in remote URLs. Analyzing an untrusted repository should therefore not execute code from it. If you find a way it does, that is a security bug.

## Reporting a vulnerability

Please do **not** open a public issue. E-mail iilhomjonov777@gmail.com with a description, the steps to reproduce and the Git and Python versions you used. You will get a reply as soon as possible, and a fix will be released before the details are made public.

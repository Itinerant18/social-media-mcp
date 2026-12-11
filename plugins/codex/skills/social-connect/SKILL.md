---
name: social-connect
description: Connect a social media account through browser OAuth. Use when the user wants to add or reconnect LinkedIn, Instagram, Facebook, Threads or X.
---

The platform to connect is: $ARGUMENTS

1. If no platform was given, ask which one: facebook, instagram, threads, x or linkedin.
2. Call `connect_account` with that platform.
3. Give the user the returned authorization URL to open in their browser. Say that it expires in 10 minutes.
4. After consent completes, call `list_accounts` and report the new target.

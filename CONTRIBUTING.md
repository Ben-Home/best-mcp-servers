# Contributing to Best MCP Servers

Thanks for helping keep [bestmcpservers.ai](https://bestmcpservers.ai) and this list useful. You can suggest a new MCP server, propose a change to an existing listing, or report a problem.

## Ways to contribute

| What | How |
| --- | --- |
| Suggest a new server | [Open a submission issue](https://github.com/Partridge12/best-mcp-servers/issues/new?template=submit-server.yml) |
| Add a server yourself | Open a pull request that adds it to [`data/servers.json`](data/servers.json) |
| Fix or report a listing | [Open an update issue](https://github.com/Partridge12/best-mcp-servers/issues/new?template=update-listing.yml) |

## Inclusion criteria

A server is listed only if it meets **all** of these:

1. It has a public GitHub repo, or is an official vendor-hosted remote documented on the vendor's own domain.
2. It is not archived and has a commit or release in the last 6 months.
3. It is installable via npm, PyPI or OCI (Docker), or has a working remote URL.
4. Its README documents its tools and setup.
5. It is not a fork, duplicate, test, demo or template.
6. It is an official vendor server, or a community server with 100 or more GitHub stars.

**Submissions are reviewed by a maintainer, and listing is not guaranteed.** Meeting the criteria makes a server eligible; maintainers also check that descriptions are accurate and based on the server's README or docs.

## Automated checks

When a submission issue is opened, or a pull request changes `data/servers.json`, a GitHub Action looks up the GitHub repo and checks that it:

- exists and is public,
- is not archived,
- is not a fork,
- has been pushed to within the last 6 months,

and reports its star count. It then labels the submission `meets-criteria` or `needs-review`. The check cannot judge README quality, installability or duplicates, so a maintainer still reviews every submission.

## Adding a server by pull request

1. Fork this repo and create a branch.
2. Add an entry to the `servers` array in `data/servers.json`:

   ```json
   {
     "slug": "example-mcp",
     "name": "Example MCP",
     "profile": "https://bestmcpservers.ai/servers/example-mcp",
     "repo": "https://github.com/owner/example-mcp",
     "docs": null,
     "stars": 1234,
     "stars_are_parent_repo": false,
     "official": false,
     "category": "dev-tools",
     "description": "One factual line, taken from the server's README or docs."
   }
   ```

   - `slug`: lowercase letters, numbers and hyphens. If the server is already on bestmcpservers.ai, use its profile slug.
   - `repo`: the GitHub repo URL, or `null` only for an official vendor-hosted remote (then set `docs` to the vendor's documentation URL).
   - `stars`: the current GitHub star count, or `null` if there is no public repo.
   - `stars_are_parent_repo`: `true` if the repo is a larger product or monorepo and the star count belongs to the parent project.
   - `official`: `true` if the server is published by the vendor of the product it connects to.
   - `category`: one of the `slug` values in the `categories` array.
   - `description`: one line. Describe only what the README or docs say; do not invent capabilities or add marketing claims.

3. Rebuild the README. Never edit `README.md` by hand.

   ```bash
   python3 scripts/generate_readme.py
   ```

4. Commit `data/servers.json` and `README.md`, then open a pull request and fill in the checklist.

## Optional badge

After your server is listed, you can add this badge to your server's README. It links to [bestmcpservers.ai](https://bestmcpservers.ai); swap in `https://bestmcpservers.ai/servers/<your-slug>` to link to your own listing. It is optional and has no effect on review.

[![Listed on BestMCPServers.ai](https://img.shields.io/badge/Listed%20on-BestMCPServers.ai-2563eb)](https://bestmcpservers.ai)

```markdown
[![Listed on BestMCPServers.ai](https://img.shields.io/badge/Listed%20on-BestMCPServers.ai-2563eb)](https://bestmcpservers.ai)
```

## Review process

- New submissions are labelled `submission`.
- The automated check adds `meets-criteria` or `needs-review`.
- A maintainer reviews the server against the criteria above, then labels it `listed` or `rejected` and explains the decision.
- Listed servers appear in this repo and may be added to [bestmcpservers.ai](https://bestmcpservers.ai).

## Listing rules

- No paid placement in this list. Any paid placement on bestmcpservers.ai is marked as sponsored.
- Keep descriptions factual and neutral.

# Setup

Steps 1 and 3 (the first key) are what you need to **find** carriers in bulk. Step 2 is what you need to **check** them properly. Both are free. With step 1 alone, Claude can load carriers one at a time and use search results, but most leads will then stay at priority D because little can be confirmed.

## 1. Allow the websites
*(Only for Claude Code on the web. On your own computer, skip this.)*

Claude's cloud environment blocks websites that are not on its list. In the environment's settings, under network access, either allow these hosts or choose full access:

| Host | For |
|---|---|
| `data.transportation.gov` | FMCSA carrier list. **The most important one** |
| `safer.fmcsa.dot.gov`, `mobile.fmcsa.dot.gov` | Checking one carrier |
| `mcp.firecrawl.dev`, `api.firecrawl.dev` | Firecrawl |
| `mcp.apollo.io` | Apollo, if you use it |

Carrier websites are all different, so reading them needs either Firecrawl (it reads the pages on its own servers) or full network access. Guide: https://code.claude.com/docs/en/claude-code-on-the-web

## 2. Firecrawl (recommended, free allowance)
Reads carrier websites, searches, and finds job ads.
1. Create an account at https://www.firecrawl.dev.
2. In Claude Code type `/mcp`, choose **firecrawl**, and sign in in the browser.
3. Say "Check that Firecrawl works".

You do not need the `FIRECRAWL_API_KEY` for this. It is only for the command-line skills (crawl, map, agent); put it in `.env` if you want those. Do not also install the Firecrawl plugin: it would duplicate this connection.

Firecrawl's no-account mode is not enough: its free limit was already used up when we tried it. In a Claude cloud environment the command-line skills also need the environment variable `NODE_USE_ENV_PROXY=1`; without it they fail with "fetch failed".

## 3. Free keys
**The first one is close to necessary.** In our live test on 2026-12-23 the FMCSA download site refused every carrier query without a key ("429 Too many requests"). A likely reason is that cloud sessions share internet addresses, so others use up the anonymous allowance. The free token gives you your own allowance.

| Key | Benefit | Where |
|---|---|---|
| `SOCRATA_APP_TOKEN` | Your own allowance for the FMCSA carrier list | https://data.transportation.gov → sign in → Developer Settings |
| `FMCSA_WEBKEY` | Optional. Official data for one carrier; `add-carrier` does nearly the same without a key | https://mobile.fmcsa.dot.gov/QCDevsite/ |

On your own computer: copy `.env.example` to `.env` and paste them there. In a cloud session: add them in the environment's settings. **Never paste a key into the chat or into a file on GitHub.**

## 4. Apollo (optional, off)
Finds names, titles and verified business emails. It is connected in the project but blocked by the budget file.
1. You need an Apollo.io account. Apollo's own pages disagree on whether every plan includes this connection, so check yours.
2. Type `/mcp`, choose **apollo**, sign in.
3. Tell Claude: "I approve Apollo, up to N credits a month." It changes `config/research.yaml`.

Looking up a person costs Apollo credits. Claude asks each time.

## 5. Playwright
Opens pages that need a real browser. It starts by itself on a computer with Node.js and Chrome. In a Claude cloud environment, add these environment variables: `PLAYWRIGHT_MCP_EXECUTABLE_PATH=/opt/pw-browsers/chromium` and `PLAYWRIGHT_MCP_SANDBOX=false`.

## 6. Using it on your own computer
```bash
git clone https://github.com/strahinja-cpu/rig-seekers-carrier-intelligence
```
```bash
cd rig-seekers-carrier-intelligence && pip install -e ".[dev]"
```
```bash
python -m carrier_intel demo
```

## What it costs
Prices were taken from search results on 2026-12-23, not from a signed-in account. Check them before you pay.

| Tool | Price seen | Limit set here |
|---|---|---|
| FMCSA data | Free | - |
| Built-in search and page reading | Part of your Claude plan | - |
| Firecrawl | About 1,000 free credits a month. A page read is 1 credit, a search is 2 per 10 results. Paid from about $16-19 a month | 50 per run, 100 per day, 800 per month |
| Apollo | Depends on your plan | Off |

Rough guide: one carrier takes about 10 page reads and 5 searches, or 20 credits. The free allowance covers about 40 carriers a month at our limit. This is an estimate: the first live pilot used no Firecrawl credits, because Firecrawl was not signed in. It needed about 4 built-in searches per carrier.

**How firm are the limits?** Claude checks the limit before it uses a paid tool, and expensive tools ask you first. The provider does not know about our limits, so also set a spending cap in your Firecrawl or Apollo account.

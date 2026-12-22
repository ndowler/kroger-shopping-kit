# Kroger Shopping Kit for Claude Desktop

> **Built on [kroger-mcp](https://github.com/CupOfOwls/kroger-mcp) by Stephen Thoemmes (MIT).** The MCP server in `src/kroger_mcp`, including the store, product and cart tools, is that project's v0.3.1 with some changes to sign-in. This repo packages it for Claude Desktop.
>
> **Unofficial.** Not affiliated with, endorsed by, or sponsored by The Kroger Co.

**What this repo adds to kroger-mcp v0.3.1:**

- Claude Desktop extension packaging: `manifest.json`, `main.py` and `scripts/build.py`
- A shopping skill for Claude (`skill/`), and the same text for Claude Projects (`PROJECT-INSTRUCTIONS.md`)
- Sign-in changes: a properly encoded sign-in link, a random `state` value and callback address check, token checks against Kroger's profile endpoint, and a sign-out that deletes the saved token
- `sign-in.py` for signing in from a terminal, and a `MCP_TRANSPORT=http` setting that runs the `kroger-mcp` command over HTTP
- Tests for sign-in and packaging, and this step-by-step guide

Shop Kroger-family grocery stores by chatting with Claude: Kroger, Fred Meyer, Ralphs, King Soopers, Fry's, Smith's, QFC, Harris Teeter, Dillons, Mariano's, Pick 'n Save and more.

You tell Claude what you need ("milk, eggs, a dozen bananas, and everything for tacos"). Claude finds your store, searches the shelves, and adds the items to your online cart. Then you open the store website, look over the cart, and check out yourself (pickup or delivery). Claude never sees your payment details and can't place an order.

**You need:** Claude Desktop (Mac or Windows), a Kroger-family shopping account (the one you use on the store website), and about 20 minutes for one-time setup.

**What you'll install:**

| File | What it is |
|---|---|
| `kroger-shopping.mcpb` | The Claude Desktop extension that talks to Kroger |
| `kroger-shopping-skill.zip` | Teaches Claude how to shop well (sizes, sales, substitutions, a recap) |
| `PROJECT-INSTRUCTIONS.md` | The same shopping know-how as text, if you'd rather use a Claude Project |

The `.mcpb` and `.zip` files are not stored in this repo. If someone sent them to you, skip to Step 1. Otherwise build them: install [uv](https://docs.astral.sh/uv/), download this repo (**Code > Download ZIP**, then unzip), open a terminal in that folder, and run:

```
uv run python scripts/build.py
```

Both files appear in the `dist` folder.

---

## Step 1. Get free Kroger developer keys (one time)

Kroger lets anyone make a free "app" key. Claude uses it to reach Kroger on your behalf.

1. Go to **https://developer.kroger.com** and click **Sign In / Register**. Create a developer account. It's separate from your shopping account, but you can use the same email.
2. Go to **My Apps** and click **Create App** (or Register App).
3. Fill it in:
   - **Name:** anything, e.g. `My Claude Shopping`.
   - **Environment:** Production.
   - **APIs / scopes:** turn on **Products** (`product.compact`), **Cart** (`cart.basic:write`), **Identity / Profile** (`profile.compact`), and **Locations**.
   - **Redirect URI:** type exactly `http://localhost:8000/callback`
4. Save. You'll see a **Client ID** and a **Client Secret**. Keep this page open; you'll paste both in Step 2. Treat the secret like a password.

## Step 2. Install the extension

1. Install or update **Claude Desktop** from https://claude.ai/download and sign in.
2. Double-click **`kroger-shopping.mcpb`**. Claude Desktop opens an install screen. (If double-clicking does nothing: in Claude Desktop open **Settings > Extensions**, then **Advanced settings > Install Extension...** and pick the file.)
3. Click **Install**, then fill in the settings:
   - **Kroger Client ID** and **Kroger Client Secret**: from Step 1.
   - **Redirect URI**: leave `http://localhost:8000/callback`.
   - **Your ZIP code**: your home ZIP.
4. Make sure the extension is switched **on**.

The first time it runs, it downloads what it needs, which can take a minute. That's normal.

## Step 3. Add the shopping skill

1. In Claude Desktop open **Settings > Capabilities** and find **Skills**. (If you see a "Code execution and file creation" switch, turn it on; skills need it.)
2. Click **Upload skill** and choose **`kroger-shopping-skill.zip`**.
3. Make sure **kroger-shopping** is switched on.

**No Skills section?** Use a Project instead: create a new Project in Claude (e.g. "Groceries"), open its **instructions** (custom instructions), and paste the contents of `PROJECT-INSTRUCTIONS.md`. Then do your shopping chats inside that Project.

## Step 4. Sign in to your store account (first time, and now and then)

Start a new chat and type:

> Sign me in to Kroger

1. Claude shows a **link**. Click it and sign in with your normal store account (the one you use on kroger.com, fredmeyer.com, etc.). Click **Authorize**.
2. Your browser lands on a page that **says it can't be reached** or won't load. **That's expected.**
3. Click the address bar at the top of that page, copy the **whole address** (it starts with `http://localhost:8000/callback?code=...`), and paste it into the chat.
4. Claude says you're signed in.

Each link works once. If something goes wrong, just say "sign me in again" for a fresh link.

## Step 5. Shop

Try things like:

- "Set my store to the Fred Meyer closest to 97201."
- "Add to my cart: 1 gallon 2% milk, a dozen large eggs, 2 lb bananas, sourdough bread, and 6 oz tomato paste."
- "Here's a recipe, add what I need for it. Assume I have salt, oil and basic spices." *(paste the recipe)*
- "Weekly list: (paste your list). Pickup, cheapest good option, store brand is fine."
- "We're nut-free. Check allergens before adding anything."
- "What's on sale in ground beef this week?"

When it's done, Claude gives a recap: what it added, any swaps and why, low-stock items, anything it couldn't find, a rough total, and a link to your cart. **Open the cart, check it, and check out** on the store website or app. You can switch pickup/delivery and time slot there.

## Important: Claude can only ADD to your cart

Kroger only lets apps **add** items. Claude **can't remove items or empty your cart.** If it adds something you don't want, it will tell you exactly what to delete, and you delete it on the cart page. Always look over your cart before paying, especially if it had items in it before you started.

Also:
- Prices and stock come from your store and can change before pickup. The total Claude gives is an estimate (no tax, fees, or weighed-item adjustments).
- Produce sold by weight is added in 1 lb steps, so you may get a little more than you asked for. Claude will mention it.
- Allergen info comes from Kroger's product data. If a product lists no allergens, that does **not** mean it's allergen-free. Always read the label.

## Troubleshooting

| Problem | Fix |
|---|---|
| Claude says "authentication required", "token expired", or adding to cart fails | Say "sign me in to Kroger again" and repeat Step 4. Sign-ins expire from time to time; that's normal. |
| "Missing KROGER_CLIENT_ID or KROGER_CLIENT_SECRET" | Open **Settings > Extensions > Kroger Shopping > Configure**, re-paste the ID and secret from developer.kroger.com (no spaces), save, and start a new chat. |
| Sign-in fails with "callback address does not match" or Kroger shows a redirect error | The Redirect URI must be **exactly** the same in your Kroger app (Step 1) and the extension settings: `http://localhost:8000/callback` |
| Sign-in fails with "state mismatch" | You used an old link. Ask for a new sign-in link and use the newest one. |
| No prices, or "store not set" | Say "set my store", give your ZIP, and pick a store. Prices and stock only show for a specific store. |
| An item isn't found | Use a simpler name ("diced tomatoes" instead of "fire-roasted petite diced tomatoes"), or search for it yourself on the store website. |
| Claude doesn't seem to use the Kroger tools | Check **Settings > Extensions**: Kroger Shopping is on. Start a new chat. If it still doesn't show, quit Claude Desktop fully (Mac: Cmd+Q; Windows: right-click the tray icon > Quit) and reopen it. |
| Extension shows an error about `uv` or fails to start | Update Claude Desktop. If it still fails, install uv (a small helper): Mac: open Terminal and run `curl -LsSf https://astral.sh/uv/install.sh \| sh`; Windows: open PowerShell and run `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"`. Then restart Claude Desktop. |

### Mac and Windows notes

- **Mac:** if macOS warns about the `.mcpb` file, use **Settings > Extensions > Advanced settings > Install Extension...** instead of double-clicking. Your sign-in and store choice are saved in `~/.local/share/kroger-mcp/`.
- **Windows:** your sign-in and store choice are saved in `%APPDATA%\kroger-mcp\`. To sign out completely, delete that folder.
- To fully reset on either: delete that folder, then sign in again.

### Sign in from a terminal (optional)

If chat sign-in doesn't work for some reason, `sign-in.py` does the same thing in a terminal. Put your keys in a file named `.env` next to it:

```
KROGER_CLIENT_ID=...
KROGER_CLIENT_SECRET=...
KROGER_REDIRECT_URI=http://localhost:8000/callback
```

then run `uv run sign-in.py`, open the link it prints, and paste the address you land on (it's hidden as you paste). The extension uses the saved sign-in automatically.

---

## For developers

Requires Python 3.10+ (and [uv](https://docs.astral.sh/uv/) for running/testing).

```
uv run python scripts/build.py   # writes dist/kroger-shopping.mcpb, dist/kroger-shopping-skill.zip, PROJECT-INSTRUCTIONS.md
uv run --extra dev pytest        # tests, including manifest/skill/build checks
```

- `manifest.json` is an [MCPB](https://github.com/modelcontextprotocol/mcpb) manifest (v0.4, `uv` server type): Claude Desktop installs the Python dependencies from `pyproject.toml`/`uv.lock` on first run. If you have Node, `npx @anthropic-ai/mcpb validate manifest.json` and `npx @anthropic-ai/mcpb pack` work too.
- `skill/kroger-shopping/SKILL.md` is the shopping playbook. Edit it there; `scripts/build.py` regenerates `PROJECT-INSTRUCTIONS.md`.
- **Without the extension:** add the server to `claude_desktop_config.json` (Claude Desktop: Settings > Developer > Edit Config) using `claude_desktop_config.example.json`. This needs uv and git installed.
- Environment variables: `KROGER_CLIENT_ID`, `KROGER_CLIENT_SECRET`, `KROGER_REDIRECT_URI` (default `http://localhost:8000/callback`), `KROGER_USER_ZIP_CODE`, optional `KROGER_TOKEN_DIR` for where tokens are stored.

## Credits and license

Built on [CupOfOwls/kroger-mcp](https://github.com/CupOfOwls/kroger-mcp) v0.3.1 by Stephen Thoemmes (MIT), with the changes listed at the top of this page, and the [kroger-api](https://pypi.org/project/kroger-api/) Python library. MIT licensed; see [LICENSE](LICENSE).

Not affiliated with or endorsed by The Kroger Co. You use your own Kroger developer keys and are subject to Kroger's API terms.

# Optional Module: Amap MCP Geo-Fencing & Commute Filtering

> Read this reference ONLY when the user cares about **location, commute time, or companies around a specific address / subway station / tech park**.
> Skip completely for remote roles or city-wide searches where job postings already list office addresses cleanly.

---

## 1. Two Decoupled Ways to Use Amap (No Single Job Board Required)

Amap MCP (`@amap/amap-maps-mcp-server`) works independently of any closed job board — pair it with **any** sourcing channel in `references/sourcing-channels.md`:

1. **Forward (Radius Company Discovery)**:
   - Geocode the user's anchor point (home address, subway station, or target tech park).
   - Search nearby companies within the chosen radius (e.g. 3–5 km) via Amap POI around search (`maps_around_search` / REST `v3/place/around`).
   - Filter out non-office POI noise (see §3), then pass the remaining real companies into **Step 1** (search their official Careers page, open boards, WeChat OA, or founder social posts for active roles and verified hiring emails).
2. **Reverse (Commute Filter on Any Role List)**:
   - Start from open roles collected across 实习僧 / Bonjour / V2EX / 牛客 / X / company Careers pages.
   - For each company with an office address, call Amap geocoding + transit/cycling/driving routing (`maps_direction_transit_integrated` / `maps_distance`) from the user's location and tag real door-to-door commute time before drafting applications.

---

## 2. Portable MCP Setup (Any MCP-Capable Client)

Configure `@amap/amap-maps-mcp-server` over **`npx` stdio** with `AMAP_MAPS_API_KEY` from the environment:

```json
{
  "mcpServers": {
    "amap": {
      "command": "npx",
      "args": ["-y", "@amap/amap-maps-mcp-server"],
      "env": {
        "AMAP_MAPS_API_KEY": "${AMAP_MAPS_API_KEY}"
      }
    }
  }
}
```

- **Hard transport rule**: always use `npx` stdio. Do **not** point MCP clients at `mcp.amap.com` over GET-SSE HTTP (it is POST-only and returns `405` / `500` on GET-SSE).
- **Prerequisites**: Node.js ≥ 22 and a free Web Service API key (`AMAP_MAPS_API_KEY`, kept in process env or `~/.agents/secrets/`, never committed or echoed).
- **No Amap MCP installed?** Fall back gracefully: use company office addresses listed on Careers pages / job boards and web search for approximate commute checks without blocking the job hunt.

---

## 3. Field-Tested POI Noise Filter (Radius Discovery)

When running radius POI search around an office park or district, raw Amap results mix real employers with neighborhood services:

- **Drop obvious non-office noise**: `驿站`, `维修`, `餐饮`, `食堂`, `酒店`, `物业`, `装饰`, `工程`, `贸易`, `进出口`, `人力资源`, `暖通`, `会展`, `健康`, `美容`, `电梯`, `书院`, `便利店`, `药房`.
- **Do NOT blindly drop** `传媒` / `广告` / `咨询` / `网络` — many real growth, content, and AI application teams register under those categories.
- **Name-gap tip**: large or well-known companies near a tech park often omit industry keywords (`科技`, `AI`) from their POI title; if the user names target companies or parks, query them explicitly alongside category search.

---

## 4. Official Links

| Link | Purpose |
|---|---|
| [https://developer.amap.com/api/mcp-server/gettingstarted](https://developer.amap.com/api/mcp-server/gettingstarted) | Official Amap MCP Server (`npx` stdio) quickstart |
| [https://lbs.amap.com/api/mcp-server/create-project-and-key](https://lbs.amap.com/api/mcp-server/create-project-and-key) | Create `AMAP_MAPS_API_KEY` |
| [https://lbs.amap.com/api/webservice/guide/api/search](https://lbs.amap.com/api/webservice/guide/api/search) | REST `v3/place/around` parameters & response schema |
| [https://lbs.amap.com/api/webservice/guide/api/georegeo](https://lbs.amap.com/api/webservice/guide/api/georegeo) | REST `v3/geocode/geo` response schema |

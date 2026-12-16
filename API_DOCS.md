# Apprel-KİP Shopping Advisor API Documentation

Last updated 2026-12-16

Source of truth used: FastAPI OpenAPI schema (`/openapi.json`) + router/controller code

## 1) General Notes

- **Base URL:** environment-dependent
- **Swagger UI path:** `/docs` (**only when `DEBUG=true`**).
  - **HTTP:** TODO: add HTTP URL after deployment
  - **HTTPS:** TODO: add HTTPS URL after deployment
- **Auth:**
  - `v1` routes use **Bearer token** (`Authorization: Bearer <firebase_id_token>`).
  - In `DEBUG=true`, token verification is bypassed and user is treated as `"debug"`.

### Run with Docker

From the project root, build the Linux/amd64 image and run it with a populated `.env` based on `env.example`. The read-only mount preserves the quoting in the Firebase service-account JSON.

```bash
docker build --platform linux/amd64 -t apprel-shopping-advisor:local .
docker run --rm -p 127.0.0.1:8080:8080 \
  --mount "type=bind,source=$PWD/.env,target=/app/.env,readonly" \
  --mount type=volume,source=apprel-models,target=/var/cache/huggingface \
  -e DEBUG=false apprel-shopping-advisor:local
```

On an NVIDIA host with a CUDA 12.4-compatible driver and container runtime, add `--gpus all` before the image name. With `FEATURE_EXTRACTOR_DEVICE=auto`, the same image uses CPU when a GPU is unavailable. Each container runs one Uvicorn worker and keeps one copy of the models and vector snapshot in memory.

The first startup downloads about 1.3 GiB of Marqo model weights plus tokenizer files. Reuse the volume across container replacements. To load cached revisions offline after the first successful startup, set `HF_HUB_OFFLINE=1`. [Hugging Face cache settings](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables#hfhuboffline)

### Azure deployment

- Route HTTP ingress to `API_PORT` (default `8080`) and probe `GET /healthz`. A successful response means both models and the latest vector snapshot have loaded. The Docker health check allows 15 minutes for a cold start. On classic App Service, set `WEBSITES_PORT=8080` and `WEBSITES_CONTAINER_START_TIME_LIMIT=900` for the same startup allowance. [App Service settings](https://learn.microsoft.com/en-us/azure/app-service/reference-app-settings)
- Mount persistent storage writable by UID `10001` at `/var/cache/huggingface`. Supply the values from `env.example` through runtime settings or secret references. Use `DEBUG=false` for Firebase token verification.
- Allow DNS resolution and outbound TCP `5432` to the PostgreSQL hostname in `POSTGRES_DSN`. The image verifies the server certificate and hostname. For private access, the container needs a route and DNS resolution through the Azure virtual network. For public access, allow the deployment's egress IP at the database firewall. [Azure PostgreSQL networking](https://learn.microsoft.com/en-us/azure/postgresql/security/security-firewall-rules) · [TLS configuration](https://learn.microsoft.com/en-us/azure/postgresql/security/security-tls-how-to-connect)
- Allow outbound HTTPS on TCP `443` to Hugging Face and its download hosts, Anthropic, Firebase and Google authentication services. Blob-backed snapshots also need the Azure Storage endpoint. Supply `VECTOR_STORE_BLOB_CONNECTION_STRING` if the snapshot pointer omits credentials. Currency conversion uses `www.ecb.europa.eu`.

---

## 2) Endpoint Reference

## Health

### `GET /healthz`
**Purpose:** Liveness check.

**Inputs:** none.

**200 Output Example**
```json
{
  "status": "ok"
}
```

---

## `v1/assistant` API

## `POST /v1/assistant/chat`
**Purpose:** Generate chat responses based on user input.

**Auth:** Bearer required.

**Inputs**

| Input | Location | Required | Type | Example                                                                                                                                                                                                                                                                                                     |
|---|---|---:|---|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `chat` | body | Yes | array[dict] | `[{ "role": "user", "content": "I am looking for a colorful shirt for the summer" }, {"role": "assistant", "content": "Name: hawaiian tropic shirt \| Categories: top \| Color: multi-color \| Style: minimal \| Season: summer \| Pattern: flower" }, { "role": "user", "content": "Make it more blue" }]` |
| `country_code` | body | No | string| `LU`                                                                                                                                                                                                                                                                                                        | `"US"` |
| `gender` | body | No | string| `Men`                                                                                                                                                                                                                                                                                                       | `"female"` |
| `min_price` | body | No | number| `100`                                                                                                                                                                                                                                                                                                       | `20` |
| `max_price` | body | No | number| `500`                                                                                                                                                                                                                                                                                                       | `150` |
| `currency` | body | No | string| `EUR`                                                                                                                                                                                                                                                                                                       | `"USD"` |

| WARNING!!! |
|:----------------------------|
| For KİP demo, sending <strong>only the "chat" parameter is sufficient</strong>. The other parameters are reserved for future development. |

**200 Output**
- `results` (array[SmartPick])
- `queries` (array[string]): The generated query strings. If it contains a single query, AI Chat returned <strong>a single product</strong> based on the user input. If it contains multiple queries, AI Chat returned <strong>a complete outfit suggestion</strong> based on the user input.
- `reasoning` (string): The friendly reasoning behind the generated queries and results.
- `status` (string): `"ok"`, `"no_delivery_coverage"`, `"no_matching_result"`, `"insufficient_description"`, `"unsupported_language"`, `"go_to_styler"`, `"out_of_scope""`, or `"inference_error"`

**Definitions of `status` values**
- `"ok"`: query generated successfully and results returned
- `"no_delivery_coverage"`: query generated successfully but no results returned due to delivery coverage
- `"no_matching_result"`: query generated successfully but no results returned due to no matching products
- `"insufficient_description"`: query generated successfully but no results returned due to insufficient description
- `"unsupported_language"`: query generated successfully but no results returned due to unsupported language
- `"go_to_styler"`: query generated successfully but no results returned due to user being better served by the Styler endpoint
- `"out_of_scope"`: query generated successfully but no results returned due to user request being out of scope for the assistant
- `"inference_error"`: query generation failed due to an inference error

**200 Example**
```json
{
  "results": [
    {
      "query": "Name: white relaxed shirt | Categories: top | Color: white | Style: minimal",
      "product_url": "https://merchant.example/item/9001",
      "image_url": "https://merchant.example/item/9001.jpg",
      "product_name": "Relaxed White Shirt"
    },
    {
      "query": "Name: white relaxed trousers | Categories: bottom | Color: white | Style: minimal",
      "product_url": "https://merchant.example/item/9002",
      "image_url": "https://merchant.example/item/9002.jpg",
      "product_name": "Relaxed White Trousers"
    }
  ],
  "queries": [
    "Name: white relaxed shirt | Categories: top | Color: white | Style: minimal",
    "Name: white relaxed trousers | Categories: bottom | Color: white | Style: minimal"
  ],
  "reasoning": "Enjoy the wedding! A tailored suit, crisp white dress shirt and leather dress shoes will give you a polished look.",
  "status": "ok"
}
```

---

## `POST /v1/assistant/more`
**Purpose:** Generate more product recommendations based on the provided query.

**Auth:** Bearer required.

**Inputs**

| Input   | Location | Required | Type | Example                                                                                                                                                                                                     |
|---------|---|---:|-----|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `query` | body | Yes | str | `"Name: Dress \| Description: Floral women's dress \| Gender: Women \| Categories: Dresses \| Material: Unknown \| Color: Unknown \| Style: Unknown \| Season: Unknown \| Pattern: Floral \| Fit: Unknown"` |

**200 Output**
- `results` (array[SmartPick])
- `status` (string): `"ok"`, `"no_matching_result"`

**Definitions of `status` values**
- `"ok"`: more results according to given query returned successfully
- `"no_matching_result"`: no results returned due to no matching products

**200 Example**
```json
{
  "results": [
    {
      "query": "Name: white relaxed shirt | Categories: top | Color: white | Style: minimal",
      "product_url": "https://merchant.example/item/9001",
      "image_url": "https://merchant.example/item/9001.jpg",
      "product_name": "Relaxed White Shirt"
    },
    {
      "query": "Name: white relaxed shirt | Categories: top | Color: white | Style: minimal",
      "product_url": "https://merchant.example/item/9002",
      "image_url": "https://merchant.example/item/9002.jpg",
      "product_name": "Relaxed White Shirt 2"
    }
  ],
  "status": "ok"
}
```

---

## `POST /v1/assistant/complete`
**Purpose:** Generates complementary fashion item suggestions according to the given input query.

**Auth:** Bearer required.

**Inputs**

| Input          | Location | Required | Type | Example                                                                                                                                                                                                     |
|----------------|---|---:|---|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `query` | body | Yes | str | `"Name: Dress \| Description: Floral women's dress \| Gender: Women \| Categories: Dresses \| Material: Unknown \| Color: Unknown \| Style: Unknown \| Season: Unknown \| Pattern: Floral \| Fit: Unknown"` |
| `country_code` | body | No | string| `LU`                                                                                                                                                                                                        | `"US"` |
| `gender`       | body | No | string| `Men`                                                                                                                                                                                                       | `"female"` |
| `min_price`    | body | No | number| `100`                                                                                                                                                                                                       | `20` |
| `max_price`    | body | No | number| `500`                                                                                                                                                                                                       | `150` |
| `currency`     | body | No | string| `EUR`                                                                                                                                                                                                       | `"USD"` |

| WARNING!!! |
|:----------------------------|
| For KİP demo, sending <strong>only the "chat" parameter is sufficient</strong>. The other parameters are reserved for future development. |

**200 Output**
- `results` (array[SmartPick])
- `status` (string): `"ok"`, `"no_delivery_coverage"`, `"no_matching_result"`, or `"inference_error"`

**Definitions of `status` values**
- `"ok"`: query generated successfully and results returned
- `"no_delivery_coverage"`: query generated successfully but no results returned due to delivery coverage
- `"no_matching_result"`: query generated successfully but no results returned due to no matching products
- `"inference_error"`: query generation failed due to an inference error

**200 Example**
```json
{
    "results": [
        {
            "query": "Name: Low-top sneakers | Description: Clean white low-top sneakers for casual wear | Gender: Women | Categories: Footwear | Material: Leather | Color: White | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Regular",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439291)p(326654)product(44191-1135064010740-V2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fit%2Fsneakers-voluminose-l11350640%3Fpelement%3D721446610%26cS%3D107)",
            "image_url": "https://static.pullandbear.net/assets/public/3375/b5ad/5e5849449c84/c75afc385ed0/11350640107-A7M/11350640107-A7M.jpg?ts=1763654387215",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 19.99,
            "currency": "EUR",
            "program_name": "PULL and BEAR IT",
            "product_name": "Sneakers Voluminose",
            "details": "Sneakers disponibili in colore bianco. Suola voluminosa. Chiusura con lacci. Soletta interna OrthoLite®Altezza della suola: 5 cm."
        },
        {
            "query": "Name: Crossbody bag | Description: Compact neutral crossbody bag | Gender: Women | Categories: Bags | Material: Unknown | Color: Tan | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Unknown",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439295)p(317297)product(40736-1404374004003-I2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fgb%2Fcasual-crossbody-bag-l14043740%3Fpelement%3D751337273%26cS%3D040)",
            "image_url": "https://static.pullandbear.net/assets/public/22f2/d8c7/25fa4712b40f/ce64d904259f/14043740040-A7M/14043740040-A7M.jpg?ts=1769439426847",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 15.99,
            "currency": "GBP",
            "program_name": "PULL and BEAR UK",
            "product_name": "Casual Crossbody Bag",
            "details": "Casual style crossbody bag. Long adjustable strap. Zip closure. Height x Length x Width: 12.8 x 19.8 x 8.9 cm."
        }
    ],
    "status": "ok"
}
```

---

## `POST /v1/assistant/complete_raw`
**Purpose:** Generates complementary fashion item suggestions according to the given input id.

**Auth:** Bearer required.

**Inputs**

| Input          | Location | Required | Type | Example                                                                                                                                                                                                     |
|----------------|---|---:|---|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `item_id` | body | Yes | str | `"10100109-500"` |

**200 Output**
- `results` (array[SmartPick])
- `status` (string): `"ok"`, `"no_delivery_coverage"`, `"no_matching_result"`, or `"inference_error"`

**Definitions of `status` values**
- `"ok"`: query generated successfully and results returned
- `"no_delivery_coverage"`: query generated successfully but no results returned due to delivery coverage
- `"no_matching_result"`: query generated successfully but no results returned due to no matching products
- `"inference_error"`: query generation failed due to an inference error

**200 Example**
```json
{
    "results": [
        {
            "query": "Name: Low-top sneakers | Description: Clean white low-top sneakers for casual wear | Gender: Women | Categories: Footwear | Material: Leather | Color: White | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Regular",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439291)p(326654)product(44191-1135064010740-V2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fit%2Fsneakers-voluminose-l11350640%3Fpelement%3D721446610%26cS%3D107)",
            "image_url": "https://static.pullandbear.net/assets/public/3375/b5ad/5e5849449c84/c75afc385ed0/11350640107-A7M/11350640107-A7M.jpg?ts=1763654387215",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 19.99,
            "currency": "EUR",
            "program_name": "PULL and BEAR IT",
            "product_name": "Sneakers Voluminose",
            "details": "Sneakers disponibili in colore bianco. Suola voluminosa. Chiusura con lacci. Soletta interna OrthoLite®Altezza della suola: 5 cm."
        },
        {
            "query": "Name: Crossbody bag | Description: Compact neutral crossbody bag | Gender: Women | Categories: Bags | Material: Unknown | Color: Tan | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Unknown",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439295)p(317297)product(40736-1404374004003-I2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fgb%2Fcasual-crossbody-bag-l14043740%3Fpelement%3D751337273%26cS%3D040)",
            "image_url": "https://static.pullandbear.net/assets/public/22f2/d8c7/25fa4712b40f/ce64d904259f/14043740040-A7M/14043740040-A7M.jpg?ts=1769439426847",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 15.99,
            "currency": "GBP",
            "program_name": "PULL and BEAR UK",
            "product_name": "Casual Crossbody Bag",
            "details": "Casual style crossbody bag. Long adjustable strap. Zip closure. Height x Length x Width: 12.8 x 19.8 x 8.9 cm."
        }
    ],
    "status": "ok"
}
```

---

## `POST /v1/assistant/refine`
**Purpose:** Generate refined product suggestions based on an outfit and a selected item.

**Auth:** Bearer required.

**Inputs**

| Input          | Location | Required | Type | Example                                                                                                                                                                                                     |
|----------------|---|---:|---|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `refine_item_id` | body | Yes | string | `"10100109-500"` |
| `outfit_item_ids` | body | Yes | List(string) | `["10078579-190", "10105371-100", "10131490-100"]` |

**200 Output**
- `results` (array[SmartPick])
- `status` (string): `"ok"`, `"refine_item_not_found"`, `"no_valid_outfit_items"`, `"no_matching_result"`, `"error_refining_outfit"`, or `"inference_error"`

**Definitions of `status` values**
- `"ok"`: query generated successfully and results returned
- `"refine_item_not_found"`: mandatory `refine_item_id` not found in the database
- `"no_valid_outfit_items"`: any of the mandatory `outfit_item_ids` not found in the database
- `"no_matching_result"`: query generated successfully but no results returned due to no matching products
- `"error_refining_outfit"`: query generation failed due to an error while refining the outfit
- `"inference_error"`: query generation failed due to an inference error

**200 Example**
```json
{
    "results": [
        {
            "query": "Name: Low-top sneakers | Description: Clean white low-top sneakers for casual wear | Gender: Women | Categories: Footwear | Material: Leather | Color: White | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Regular",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439291)p(326654)product(44191-1135064010740-V2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fit%2Fsneakers-voluminose-l11350640%3Fpelement%3D721446610%26cS%3D107)",
            "image_url": "https://static.pullandbear.net/assets/public/3375/b5ad/5e5849449c84/c75afc385ed0/11350640107-A7M/11350640107-A7M.jpg?ts=1763654387215",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 19.99,
            "currency": "EUR",
            "program_name": "PULL and BEAR IT",
            "product_name": "Sneakers Voluminose",
            "details": "Sneakers disponibili in colore bianco. Suola voluminosa. Chiusura con lacci. Soletta interna OrthoLite®Altezza della suola: 5 cm."
        },
        {
            "query": "Name: Crossbody bag | Description: Compact neutral crossbody bag | Gender: Women | Categories: Bags | Material: Unknown | Color: Tan | Style: Casual | Season: Unknown | Pattern: Solid | Fit: Unknown",
            "reasoning": null,
            "match_score": null,
            "product_url": "https://pdt.tradedoubler.com/click?a(3439295)p(317297)product(40736-1404374004003-I2026)ttid(19)url(https%3A%2F%2Fwww.pullandbear.com%2Fgb%2Fcasual-crossbody-bag-l14043740%3Fpelement%3D751337273%26cS%3D040)",
            "image_url": "https://static.pullandbear.net/assets/public/22f2/d8c7/25fa4712b40f/ce64d904259f/14043740040-A7M/14043740040-A7M.jpg?ts=1769439426847",
            "brand": "Pull&Bear",
            "color": "Black",
            "price": 15.99,
            "currency": "GBP",
            "program_name": "PULL and BEAR UK",
            "product_name": "Casual Crossbody Bag",
            "details": "Casual style crossbody bag. Long adjustable strap. Zip closure. Height x Length x Width: 12.8 x 19.8 x 8.9 cm."
        }
    ],
    "status": "ok"
}
```

# Free and self-hosted AnswerThePublic alternatives (research accessed 2026-12-08)

## Which approaches can generate ATP-like questions, trees, related searches, and PAA?

### Takeaway
There is no clearly documented, official Google API for “People Also Ask” or Google Search autocomplete suitable as a free ATP replacement. A small internal platform can nevertheless combine (1) Google autocomplete suggestions, expanded recursively with question/word modifiers, (2) SERP/PAA results obtained through a paid proxy/API, and (3) first-party Google Ads/Search Console data where the product already has access. Pure open-source options exist, but they are mostly thin scrapers rather than maintained data services.

### Cited Findings
- `khaouitiabdelhakim/Google-Suggestion-Scraper` describes itself as a simple script that scrapes Google autocomplete suggestions for a query; GitHub reports JavaScript, 2 stars, no declared license, and last push in April 2024. [GitHub repository/API metadata](https://github.com/khaouitiabdelhakim/Google-Suggestion-Scraper) [GitHub API](https://api.github.com/repos/khaouitiabdelhakim/Google-Suggestion-Scraper)
- `CrossOverSocial/CrossOver-Scrapers` includes scrapers for Google Autocomplete, YouTube, and Reddit; GitHub reports Python, MIT license, 2 stars, and last push January 2024. [GitHub repository/API metadata](https://github.com/CrossOverSocial/CrossOver-Scrapers) [GitHub API](https://api.github.com/repos/CrossOverSocial/CrossOver-Scrapers)
- `sundios/people-also-ask` is a Python/Selenium Google PAA scraper explicitly intended to collect questions for SEO/content ideas; GitHub reports 143 stars, 35 forks, and a January 2026 push, but the repository is a scraper, not an official Google API. [GitHub repository/API metadata](https://github.com/sundios/people-also-ask) [GitHub API](https://api.github.com/repos/sundios/people-also-ask)
- `grumpyp/people_also_asked` is an MIT-licensed Python crawler for Google and Bing “what people also ask”; GitHub reports 12 stars, 3 forks, and last push May 2021, so maintenance/reliability should be treated as uncertain. [GitHub repository/API metadata](https://github.com/grumpyp/people_also_asked) [GitHub API](https://api.github.com/repos/grumpyp/people_also_asked)
- `Shawnte519/google-people-also-ask-scraper` is another Python/Selenium scraper that claims structured PAA extraction for SEO; GitHub reports 3 stars and no declared license. [GitHub repository/API metadata](https://github.com/Shawnte519/google-people-also-ask-scraper) [GitHub API](https://api.github.com/repos/Shawnte519/google-people-also-ask-scraper)
- Google Custom Search JSON API returns web/image search JSON, not PAA or autocomplete; Google says it is closed to new customers and existing customers must transition by January 1, 2027. Existing customers receive 100 queries/day free, then $5/1,000 queries (up to 10,000/day). [Google Custom Search JSON API overview](https://developers.google.com/custom-search/v1/overview)
- AlsoAsked is a hosted PAA-tree product rather than a free/self-hosted replacement, but it illustrates the target capability: its current page advertises deep search, bulk searches, CSV/PNG export, API access, and a $12/month Basic tier with 100 credits; Lite is $23/300 credits and Pro $47/1,000 credits. [AlsoAsked pricing](https://alsoasked.com/pricing)

### Inferences
- The most practical zero-subscription MVP is an internal autocomplete collector: generate seeds with `how/what/why/when/where/can/is/are/should`, append alphabet characters and prepositions, query the suggestion endpoint, normalize/dedupe, and recurse to a bounded depth. This produces a tree-like question graph but not genuine PAA answers.
- PAA scraping should be an optional provider behind an adapter. SERP markup and selectors change, and PAA is query-, locale-, device-, and time-dependent; preserving raw HTML/JSON plus retrieval timestamp is important for debugging and reproducibility.
- If the platform needs answers, source URLs, or deeper “question clusters,” a SERP API is operationally safer than embedding Selenium, even though it is no longer free.

### Gaps
- Google does not publish a supported general-purpose PAA API in the sources reviewed; do not represent undocumented endpoints as an official API.
- Repository star counts and push dates are useful maintenance signals, not guarantees of correctness, security, or production readiness.

## What are the free/self-hosted options’ setup burden, reliability, and API fit?

### Takeaway
Autocomplete-only code is low-effort to integrate and can run entirely in the platform’s own worker/container, but it has no SLA, no stable schema, and likely rate-limit/CAPTCHA exposure. Selenium PAA crawlers are substantially heavier (browser binaries, selector maintenance, concurrency control, proxy/IP management) and are not good default dependencies for a small product unless usage is very low and legal review accepts the risk.

### Cited Findings
- The PAA projects above identify Selenium/browser crawling in their GitHub topics/descriptions, while the autocomplete projects are small scripts. That implies materially different deployment footprints: a lightweight HTTP client for suggestions versus a browser runtime for rendered SERPs. [PAA project metadata](https://api.github.com/repos/sundios/people-also-ask) [autocomplete project metadata](https://api.github.com/repos/khaouitiabdelhakim/Google-Suggestion-Scraper)
- The MIT license is explicitly present on CrossOver-Scrapers and `grumpyp/people_also_asked`; the Google-Suggestion-Scraper and Shawnte519 PAA repositories report no declared license. [CrossOver API metadata](https://api.github.com/repos/CrossOverSocial/CrossOver-Scrapers) [grumpyp API metadata](https://api.github.com/repos/grumpyp/people_also_asked) [Google-Suggestion API metadata](https://api.github.com/repos/khaouitiabdelhakim/Google-Suggestion-Scraper)
- GitHub metadata shows most candidates have very small communities (often 1–3 stars), while the largest identified PAA scraper has 143 stars and was pushed in January 2026. [GitHub search/API results](https://api.github.com/search/repositories?q=people+also+ask+scraper&sort=stars&order=desc)
- Google’s terms prohibit automated access to content where it violates machine-readable instructions, and prohibit abuse/interference; Google also says it may suspend access for violating terms or scraping content that does not belong to the user. [Google Terms of Service](https://policies.google.com/terms)
- Google’s API policy says not to use undocumented APIs without express permission and not to reverse engineer undocumented Google API Services. This is directly relevant to treating internal autocomplete/PAA endpoints as unsupported and legally risky. [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy)

### Inferences
- Recommended internal architecture: `Provider` interface (`autocomplete`, `serp_paa`, `bing_suggestions`, `keyword_data`), queue with per-provider rate limits, exponential backoff, cache keyed by engine/locale/device/query, and a provenance record containing provider, URL, timestamp, HTTP status, and parser version.
- For a small internal SEO platform, start with autocomplete plus user-supplied seed lists and do not use browser automation in the request path. Run any PAA crawler as an isolated, manually enabled batch job with strict quotas.
- “Self-hosted” moves infrastructure and operational risk in-house; it does not make upstream scraping authorized, stable, or free of proxy/anti-bot costs.

### Gaps
- The public repository pages do not provide reliable benchmark data for success rate, CAPTCHA frequency, latency, or selector breakage. Those need a controlled pilot against the target countries/languages.
- No reviewed open-source repository offers a maintained, documented REST API with versioned output and an SLA.

## What hosted APIs avoid scraping, and what do they cost?

### Takeaway
Hosted SERP APIs are the strongest reliability option for a small platform that needs PAA and related SERP features, but they are not free. A hybrid design can keep autocomplete free/self-hosted and spend API credits only on prioritized PAA expansion. DataForSEO is pay-as-you-go with a stated $50 minimum top-up; SerpApi has a 250-search/month free tier and a $25/month 1,000-search Starter tier; AlsoAsked is a more direct PAA-tree product starting at $12/month.

### Cited Findings
- SerpApi’s current pricing lists Free at $0/250 searches per month, Starter at $25/1,000, Developer at $75/5,000, and Production at $150/15,000; it advertises Google search results API coverage and counts successful searches, with cached/errored/failed searches not counted. [SerpApi pricing](https://serpapi.com/pricing)
- SerpApi’s pricing page states month-to-month cancellation, and its production-and-above plans include a “Legal Shield” feature; this is a vendor feature, not a determination that a customer’s particular use is lawful. [SerpApi pricing](https://serpapi.com/pricing)
- DataForSEO documents a SERP API, Google Autocomplete SERP API, keyword-data APIs, and API docs; its pricing page states pay-as-you-go, no subscriptions, a $50 minimum top-up, and non-expiring balance. The page advertises SERP API pricing from $0.0006/SERP view, but exact autocomplete/PAA cost depends on the endpoint and parameters. [DataForSEO API catalog/pricing](https://dataforseo.com/pricing) [DataForSEO API docs](https://docs.dataforseo.com/v3)
- DataForSEO’s pricing page also describes Google SERP, Google Ads, Google Trends, and keyword research APIs, so it can cover both question discovery and metrics in one vendor, subject to endpoint-specific pricing and account minimums. [DataForSEO pricing](https://dataforseo.com/pricing)
- AlsoAsked’s current pricing is $12/month for 100 credits, $23/month for 300, and $47/month for 1,000; each listed tier includes API access and deep search. [AlsoAsked pricing](https://alsoasked.com/pricing)
- Google Custom Search’s existing-customer pricing is 100 free queries/day and $5/1,000 beyond that, but it is not a PAA/autocomplete API and is closed to new customers. [Google Custom Search JSON API](https://developers.google.com/custom-search/v1/overview)

### Inferences
- For a low-volume prototype, SerpApi Free can validate PAA parsing, while AlsoAsked Basic is cheaper if the desired output is specifically a question tree rather than arbitrary SERP JSON.
- For a self-hosted product with predictable low volume, DataForSEO’s per-use model may be preferable to a recurring subscription, but the $50 minimum top-up means it is not “free.”
- Do not compare credits one-for-one: a “search,” “credit,” task, and SERP view can represent different amounts of returned data. Model total cost using the exact request pattern and expansion depth.

### Gaps
- The reviewed pricing pages did not expose a single authoritative current per-request PAA price for every vendor. Confirm endpoint-level pricing, minimum balances, taxes, and geographic availability before procurement.
- SerpApi and DataForSEO are data providers, not self-hosted software; vendor dependency and data-retention/terms review remain necessary.

## What legal, terms, and reliability risks should guide an internal implementation?

### Takeaway
The lowest-risk route is to use documented vendor APIs or first-party Google products, cache minimally, honor provider terms, and treat direct Google/Bing scraping as an experimental internal fallback subject to counsel review. “Internal-only” reduces distribution and privacy exposure but does not automatically override search-engine terms, robots instructions, contract restrictions, or anti-bot controls.

### Cited Findings
- Google’s current Terms say users must not abuse/interfere with services, must not use automated means in violation of machine-readable instructions such as robots.txt, and may lose access for violating terms or scraping content that does not belong to them. [Google Terms](https://policies.google.com/terms)
- Google’s API Services policy states that undocumented APIs may not be used without express permission and that developers must not reverse engineer undocumented Google API Services. [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy)
- Microsoft’s Services Agreement prohibits circumventing restrictions and “impermissible scraping,” and says services are provided as-is without guarantees of uninterrupted, timely, secure, or error-free operation. [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement)
- Google’s Custom Search API is being sunset for existing customers on January 1, 2027, demonstrating that even documented Google search interfaces can be withdrawn and should not be the only platform dependency. [Google Custom Search JSON API overview](https://developers.google.com/custom-search/v1/overview)
- GitHub repository metadata shows that some otherwise usable scraper code has no declared license; copying such code into a commercial/internal platform creates avoidable provenance and permission problems. [Google-Suggestion-Scraper metadata](https://api.github.com/repos/khaouitiabdelhakim/Google-Suggestion-Scraper) [Shawnte519 PAA metadata](https://api.github.com/repos/Shawnte519/google-people-also-ask-scraper)

### Inferences
- Keep raw upstream responses access-controlled and set a retention policy; expose derived questions and source/provenance rather than reproducing whole SERP pages or answer text by default.
- Add kill switches, quotas, a provider health dashboard, parser fixtures, and a fallback to Bing/other licensed SERP providers. Never rotate identities or bypass CAPTCHA as a default design requirement.
- Before production use, review jurisdiction-specific scraping law, Google/Bing terms, robots directives, vendor redistribution rights, and whether the platform will show results to third parties. This is a legal-review item, not an engineering assumption.

### Gaps
- This research is not legal advice and does not resolve whether a particular autocomplete/PAA request pattern is permitted in the project’s jurisdiction.
- No source reviewed supplied an SLA or independent accuracy benchmark for the open-source scrapers; reliability must be measured in a pilot.

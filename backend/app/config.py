from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings

# Sentinel value used for the default admin password when none is supplied; the
# production entrypoint refuses to seed an admin with it.
DEFAULT_ADMIN_PASSWORD_PLACEHOLDER = "changeme"


class Settings(BaseSettings):
    database_url: str = "postgresql://ragseo:changeme@localhost:5432/ragseo"
    redis_url: str = "redis://localhost:6379"
    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-5-5"  # current Sonnet (4-5 retired Nov 30, 2026)
    # Analyst-stage speed knobs (see overseer Step 3):
    # - analyst_model: empty -> llm_model. Set a Haiku-class model for the
    #   classificatory Analyst batches; planning stages keep llm_model.
    # - analyst_concurrency: independent Analyst batches run in parallel.
    # - analyst_max_keywords_per_domain: 0 = unlimited (every keyword gets an
    #   LLM call); >0 triages to the top-N by priority/impressions and the
    #   remainder take the deterministic fallback.
    # - analyst_cache_enabled: reuse Analyst results across runs when the
    #   keyword's evidence fingerprint is unchanged.
    analyst_model: str = ""
    analyst_concurrency: int = 4
    analyst_max_keywords_per_domain: int = 0
    analyst_cache_enabled: bool = True
    llm_max_tokens: int = 8000
    # Claude 5.x models think before answering by default, and thinking tokens
    # count against max_tokens. This headroom is added to every request's
    # max_tokens on those models so thinking cannot truncate the reply.
    llm_thinking_headroom_tokens: int = 16000
    # Optional effort level for 5.x models ("low" | "medium" | "high").
    # Empty -> the API default (high). Lower = cheaper and faster, less thinking.
    llm_effort: str = ""
    # Structured planning stages (Intel Pack, Strategist, Execution Plan, full
    # plan) return large JSON documents; 8000 tokens truncates a full Doc 153
    # plan, which then fails with no fallback by design.
    llm_plan_max_tokens: int = 16000
    # LLM call resilience (Fix 5): the client timeout must stay below the
    # celery soft limit (600s) so a single request timeout fits inside one
    # task slot, and the retry budget stays bounded so a flaky provider cannot
    # silently eat the whole hard limit (900s).
    llm_timeout_seconds: int = 540
    llm_max_retries: int = 2
    llm_retry_backoff_base: float = 2.0  # backoff = base * 2**attempt
    # Conversational agents run inside one HTTP request, not a 600s Celery
    # slot, so they get their own shorter budget and token cap. The deadline is
    # the wall-clock cap for a whole answer (including one retry); the per-call
    # timeout stays below it.
    chat_timeout_seconds: int = 60
    chat_deadline_seconds: int = 100
    chat_max_retries: int = 1
    chat_heartbeat_seconds: float = 15.0
    chat_max_tokens: int = 2048
    chat_model: str = ""  # empty -> llm_model
    # Chat answers must land inside chat_timeout_seconds, so 5.x models run
    # at low effort there (short or no thinking). Empty -> API default.
    chat_effort: str = "low"
    chat_retrieval_top_k: int = 10
    chat_history_messages: int = 20
    chat_history_chars: int = 8000
    # Interactive abuse/cost guards. Limits are per user; Redis is the counter
    # store. ``chat_rate_limit_enabled=False`` disables both the throttles and
    # the daily token budget (tests set this).
    chat_rate_limit_enabled: bool = True
    chat_rate_limit_per_minute: int = 6
    chat_rate_limit_per_hour: int = 60
    chat_daily_token_budget: int = 200_000
    # Optional per-million-token prices. Leave at 0 to show usage without
    # inventing a dollar estimate.
    chat_input_price_per_mtok: float = 0.0
    chat_output_price_per_mtok: float = 0.0
    secret_key: str = "change-this-to-a-random-string"
    session_expiry_hours: int = 24
    default_admin_username: str = "admin"
    default_admin_password: str = DEFAULT_ADMIN_PASSWORD_PLACEHOLDER
    doctrine_path: str = "/app/doctrine"
    # Writable folder for doctrine .md uploaded through the website
    # (POST /api/ingest/doctrine/upload). doctrine_path is the baked, read-only
    # library; the two are scanned as a union so the hourly celery reconcile
    # cannot mark uploads `missing`.
    doctrine_upload_path: str = "/app/uploads/doctrine"
    external_data_path: str = "/app/external"
    external_upload_path: str = "/app/uploads/external"

    # ---------------------------------------------------------------- SEO sources
    # Every credential lives in the backend (never in the browser bundle) and
    # every adapter is off by default: a fresh checkout cannot spend money or
    # call a gated vendor before a human has supplied credentials/permission.
    seo_sources_enabled: bool = False
    google_application_credentials: str = ""
    gsc_enabled: bool = False
    gsc_credentials_file: str = ""
    # Exact siteUrl strings, e.g. "sc-domain:example.com,https://www.example.com/".
    gsc_properties: str = ""
    gsc_rate_limit_per_minute: int = 60
    gsc_row_limit: int = 25000
    gsc_max_pages: int = 20
    ga4_enabled: bool = False
    ga4_credentials_file: str = ""
    # Numeric GA4 property IDs (not measurement IDs like G-XXXX).
    ga4_property_ids: str = ""
    # Optional "123456789=example.com" pairs; unlisted IDs fall back to the ID.
    ga4_domain_map: str = ""
    ga4_max_concurrency: int = 5
    ga4_row_limit: int = 10000
    ahrefs_enabled: bool = False
    ahrefs_api_key: str = ""
    ahrefs_domains: str = ""
    ahrefs_monthly_unit_cap: int = 200000  # Lite; recommended starting tier
    ahrefs_payg_enabled: bool = False
    ahrefs_rate_limit_per_minute: int = 60
    # Written human approval for a local mirror / redistribution. Never implied
    # by the kill switch: paid sources stay inert until this is explicitly set.
    ahrefs_mirror_approved: bool = False
    # Live reader report. It reads on demand into a process cache (no vendor
    # rows are persisted) and still respects the kill switch, the mirror
    # approval gate above, the rate limit and the monthly unit cap.
    ahrefs_country: str = "us"
    ahrefs_max_keywords: int = 30
    ahrefs_serp_top_positions: int = 10
    ahrefs_report_ttl_seconds: int = 1800
    ahrefs_include_drive_keywords: bool = True
    ahrefs_report_keywords: str = ""
    # Serper.dev query intelligence: Google PAA and related-search evidence.
    # The key is backend-only and must never be exposed to the browser.
    serper_enabled: bool = False
    serper_api_key: str = ""
    serper_api_url: str = "https://google.serper.dev"
    serper_storage_approved: bool = False
    serper_language: str = "en"
    serper_region: str = "us"
    serper_result_count: int = 10
    serper_timeout_seconds: float = 30.0
    serper_rate_limit_per_minute: int = 30
    # Retained only so historical ATP rows/tests can be read during migration;
    # ATP is no longer registered, scheduled, or exposed in the UI.
    atp_enabled: bool = False
    atp_api_key: str = ""
    atp_workspace_id: str = ""
    atp_rate_limit_per_minute: int = 50
    atp_storage_approved: bool = False
    # AlsoAsked API v1.1: live PAA questions and answers. A live key starts
    # with ``aa-live-``; a sandbox key starts with ``aa-sandbox-`` and is sent
    # to the sandbox host instead. No volume/CPC values are returned.
    alsoasked_enabled: bool = False
    alsoasked_api_key: str = ""
    alsoasked_storage_approved: bool = False
    alsoasked_language: str = "en"
    alsoasked_region: str = "us"
    alsoasked_depth: int = 2
    alsoasked_rate_limit_per_minute: int = 30
    ubersuggest_enabled: bool = False
    ubersuggest_mcp_url: str = ""
    ubersuggest_daily_searches: int = 150  # Individual plan
    ubersuggest_monthly_credits: int = 250  # Individual plan
    ubersuggest_terms_approved: bool = False
    ubersuggest_domains: str = ""
    ubersuggest_rate_limit_per_minute: int = 30  # MCP calls share web-app quotas
    # DataForSEO (pay-as-you-go): replaces Ubersuggest for keyword volume,
    # CPC, competition, difficulty and ranked keywords. Credentials come from
    # DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD (the API login/password from
    # app.dataforseo.com/api-access, not the account email/password). The
    # ToS allows indefinite internal storage, so each pull is kept as a
    # dated snapshot. Reads are free; only an admin refresh spends money.
    dataforseo_enabled: bool = False
    dataforseo_login: str = ""
    dataforseo_password: str = ""
    dataforseo_api_url: str = "https://api.dataforseo.com"
    # Default: MasterShield, Klean Gutter, MMGG.
    dataforseo_domains: str = "mastershield.com,kleangutter.com,micromeshgutterguards.com"
    # Extra keywords to price even if no tracked domain ranks for them.
    dataforseo_keywords: str = ""
    dataforseo_location_code: int = 2840  # United States
    dataforseo_language_code: str = "en"
    dataforseo_ranked_limit: int = 100  # ranked keywords per domain per pull
    dataforseo_history_months: int = 24
    # Hard ceiling on spend for one refresh (USD); calls stop once reached.
    dataforseo_max_cost_per_refresh: float = 1.0
    dataforseo_rate_limit_per_minute: int = 60
    visby_enabled: bool = False
    visby_mcp_url: str = ""
    visby_storage_approved: bool = False
    visby_domains: str = ""
    visby_visibility_engines: str = "chatgpt,claude,google_ai_overview"
    visby_rate_limit_per_minute: int = 30
    # SERP exports arrive as a shared Google Drive folder, not a vendor API.
    # The folder id is safe to keep in config; access is still gated by the
    # read-only credential and the master SEO kill switch.
    serp_enabled: bool = False
    serp_credentials_file: str = ""
    serp_drive_folder_id: str = "1oYJz6wdZTbSiFthEo2-XmOFjG58yxYxE"
    serp_drive_folder_url: str = "https://drive.google.com/drive/folders/1oYJz6wdZTbSiFthEo2-XmOFjG58yxYxE"
    # Outbound SERP data-collection dispatch: keywords submitted from the
    # SERP reporting surface are POSTed here (n8n) so collection can be kicked
    # off externally. Server-side only; never exposed to the browser.
    serp_webhook_url: str = "https://n8n.yourbrandagents.com/webhook/SERP-data-collection-n8n"

    environment: str = "development"  # "development" | "production"
    cors_origins: str = "http://localhost:3000"

    voyage_api_key: str = ""
    voyage_api_url: str = "https://api.voyageai.com/api/v1/embeddings"
    ollama_base_url: str = "http://localhost:11434"
    embedding_provider: str = "ollama"  # "ollama" | "voyage" | "none"
    embedding_model: str = "nomic-embed-text"  # 768-dim. Ollama clamps ALL nomic tags to 2048-token context
    embedding_dimensions: int = 768
    embedding_batch_size: int = 64
    embedding_context_length: int = 2048  # Ollama nomic hard cap (GGUF clamps despite params 8192)
    embedding_chars_per_token: float = 4.0  # chars-per-token budget for truncating oversized inputs

    retrieval_top_k: int = 8
    context_budget_chars: int = 24000
    chunk_max_chars: int = 4000
    governing_doc_max_chars: int = 20000
    # Writer, Auditor and full-plan doctrine is loaded whole. Their playbooks
    # (Doc 316 ~50k, Doc 328 ~157k, Doc 153 ~183k chars) were being cut at
    # governing_doc_max_chars, which dropped most of their rules.
    agent_doc_max_chars: int = 350_000  # Doc 114-KBH (KB held rows) is ~290k

    scope_packaging_checks: bool = (
        True  # demote Doc 192 publish-readiness findings until Phase 4 packaging lands
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @staticmethod
    def _split_csv(value: str) -> list[str]:
        return [item.strip() for item in value.split(",") if item.strip()]

    @property
    def gsc_property_list(self) -> list[str]:
        return self._split_csv(self.gsc_properties)

    @property
    def ga4_property_id_list(self) -> list[str]:
        return self._split_csv(self.ga4_property_ids)

    @property
    def gsc_credentials_path(self) -> str:
        return self.gsc_credentials_file or self.google_application_credentials

    @property
    def ahrefs_domain_list(self) -> list[str]:
        return self._split_csv(self.ahrefs_domains)

    @property
    def ahrefs_report_keyword_list(self) -> list[str]:
        return self._split_csv(self.ahrefs_report_keywords)

    @property
    def ubersuggest_domain_list(self) -> list[str]:
        return self._split_csv(self.ubersuggest_domains)

    @property
    def dataforseo_domain_list(self) -> list[str]:
        return self._split_csv(self.dataforseo_domains)

    @property
    def dataforseo_keyword_list(self) -> list[str]:
        return self._split_csv(self.dataforseo_keywords)

    @property
    def visby_domain_list(self) -> list[str]:
        return self._split_csv(self.visby_domains)

    @property
    def visby_visibility_engine_list(self) -> list[str]:
        return self._split_csv(self.visby_visibility_engines)

    @property
    def ga4_domain_map_dict(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for item in self._split_csv(self.ga4_domain_map):
            if "=" in item:
                property_id, domain = item.split("=", 1)
                mapping[property_id.strip()] = domain.strip()
        return mapping

    @property
    def ga4_credentials_path(self) -> str:
        return self.ga4_credentials_file or self.google_application_credentials

    @property
    def serp_credentials_path(self) -> str:
        return self.serp_credentials_file or self.google_application_credentials

    def source_enabled(self, source: str) -> bool:
        """One master kill switch plus a per-adapter switch (all default off)."""
        if not self.seo_sources_enabled:
            return False
        return bool(getattr(self, f"{source}_enabled", False))

    def source_approved(self, source: str) -> bool:
        """Extra written-permission gate for commercial sources.

        Google's first-party APIs need no extra flag. Paid/vendor adapters do:
        a human must record the approval in config before any request is sent.
        """
        flag = {
            "ahrefs": "ahrefs_mirror_approved",
            "atp": "atp_storage_approved",  # legacy data/tests; no active route
            "serper": "serper_storage_approved",
            "alsoasked": "alsoasked_storage_approved",
            "ubersuggest": "ubersuggest_terms_approved",
            "visby": "visby_storage_approved",
        }.get(source)
        return True if flag is None else bool(getattr(self, flag, False))

    @property
    def embeddings_enabled(self) -> bool:
        if self.embedding_provider == "voyage":
            return bool(self.voyage_api_key)
        if self.embedding_provider == "ollama":
            return bool(self.ollama_base_url)
        return False

    @model_validator(mode="after")
    def _fail_fast_on_default_secrets_in_production(self) -> "Settings":
        # A redeploy with a lost/missing .env silently falls back to the
        # placeholder defaults below. In production that is a known-credential
        # exposure, so refuse to boot instead. Runs at Settings() construction,
        # which happens eagerly in main.py / celery_app.py / database.py.
        if self.environment != "production":
            return self
        problems: list[str] = []
        if self.secret_key == "change-this-to-a-random-string":
            problems.append("SECRET_KEY is still the default placeholder")
        if "changeme" in self.database_url:
            problems.append("DATABASE_URL still uses the default password 'changeme'")
        if self.default_admin_password == DEFAULT_ADMIN_PASSWORD_PLACEHOLDER:
            problems.append("DEFAULT_ADMIN_PASSWORD is still the default placeholder")
        if problems:
            raise ValueError(
                "Refusing to start with ENVIRONMENT=production and insecure defaults: "
                + "; ".join(problems)
                + ". Set real values in the .env file."
            )
        return self

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()

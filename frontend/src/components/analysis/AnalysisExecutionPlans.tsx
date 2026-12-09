"use client";

import Link from "next/link";
import { useState } from "react";
import { useSWRConfig } from "swr";
import { Spinner } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  approveExecutionPlanFull,
  approveExecutionPlanSkeleton,
  createJobFromExecutionPlan,
  generateExecutionPlanFull,
  useExecutionPlans,
  useRunPageMap,
} from "@/lib/hooks/useAnalysis";
import type { ExecutionPlanItem, FullExecutionPlan, PageMapMatchStatus } from "@/types/analysis";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm leading-6 text-ink">{value || "Not available"}</dd>
    </div>
  );
}

function ApprovalBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    pending: "bg-warning/10 text-warning",
    approved: "bg-success/10 text-success",
    rejected: "bg-danger/10 text-danger",
    not_required: "bg-info/10 text-info",
  };
  return (
    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${colors[status] ?? "bg-info/10 text-info"}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}

const PAGE_MAP_STYLES: Record<PageMapMatchStatus, string> = {
  matched: "bg-success/10 text-success",
  new_page: "bg-info/10 text-info",
  cannibalization_risk: "bg-danger/10 text-danger",
  review_required: "bg-warning/10 text-warning",
};

function PageMapBadge({ status }: { status: PageMapMatchStatus | null | undefined }) {
  if (!status) {
    return (
      <span className="rounded-full bg-line-soft px-2 py-1 text-xs font-semibold text-muted">
        page map unresolved
      </span>
    );
  }
  return (
    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${PAGE_MAP_STYLES[status]}`}>
      page map: {status.replaceAll("_", " ")}
    </span>
  );
}

function PageMapDetail({ plan }: { plan: ExecutionPlanItem }) {
  const match = plan.page_map_match;
  if (!match) {
    return (
      <p className="mt-2 text-sm text-muted">
        Page Map matching has not run for this plan yet.
      </p>
    );
  }

  return (
    <div className="mt-3 rounded-card border border-line-soft bg-raised px-3 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <PageMapBadge status={match.status} />
        <span className="text-xs text-muted">
          {match.page_map_entry_count} pages checked
          {match.domain ? ` · ${match.domain}` : ""}
        </span>
      </div>
      <p className="mt-2 text-sm text-ink">{match.existing_content_check}</p>
      {match.canonical_url_issues.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-danger">
          {match.canonical_url_issues.map((issue) => (
            <li key={issue}>{issue}</li>
          ))}
        </ul>
      )}
      {match.candidates.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            Closest Page Map candidates
          </p>
          <ul className="mt-1 space-y-1 text-xs text-ink">
            {match.candidates.map((candidate) => (
              <li key={candidate.entry_id}>
                {candidate.url} · {candidate.status} · match {Math.round(candidate.score * 100)}%
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function SkeletonDetail({ plan }: { plan: ExecutionPlanItem }) {
  const skeleton = plan.skeleton;
  if (!skeleton) {
    return <p className="mt-2 text-sm text-muted">Skeleton not yet generated.</p>;
  }

  return (
    <div className="mt-4 space-y-4">
      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Intent verdict</p>
        <p className="mt-1 text-sm text-ink">{skeleton.intent_verdict}</p>
      </div>

      <dl className="grid gap-4 sm:grid-cols-2">
        <Field label="H1" value={skeleton.h1} />
        <Field label="Meta title" value={skeleton.meta_title} />
        <Field label="Win vector" value={skeleton.win_vector} />
        <Field label="Content angle" value={skeleton.content_angle} />
        <Field label="Archetype" value={`${skeleton.archetype_primary}${skeleton.archetype_secondary ? ` + ${skeleton.archetype_secondary}` : ""}`} />
        <Field label="Canonical URL" value={skeleton.canonical_url ?? plan.canonical_url ?? "Not resolved"} />
        <Field label="Existing content" value={skeleton.existing_content_check} />
      </dl>

      <PageMapDetail plan={plan} />

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Key takeaways</p>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-ink">
          {skeleton.key_takeaways.map((bullet, i) => (
            <li key={i}>{bullet}</li>
          ))}
        </ol>
      </div>

      {skeleton.above_fold_faqs.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Above-fold FAQs</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink">
            {skeleton.above_fold_faqs.map((faq) => (
              <li key={faq}>{faq}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">H2 structure</p>
        <div className="mt-2 space-y-2">
          {skeleton.h2_sections.map((section, i) => (
            <div key={i} className="rounded-card border border-line-soft bg-canvas px-3 py-2">
              <p className="text-sm font-semibold text-ink">{section.h2}</p>
              <p className="mt-1 text-xs text-muted">
                {section.narrative_role}{section.keyword_target ? ` · ${section.keyword_target}` : ""}
              </p>
              <p className="mt-1 text-xs text-muted">{section.strategic_why}</p>
              {section.h3_subsections.length > 0 && (
                <ul className="mt-1 list-disc pl-5 text-xs text-muted">
                  {section.h3_subsections.map((h3) => (
                    <li key={h3}>{h3}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>

      {skeleton.open_questions.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Open questions</p>
          <ul className="mt-2 space-y-1 pl-5 text-sm text-ink">
            {skeleton.open_questions.map((question) => (
              <li
                key={question}
                className={
                  question.includes("[BLOCKS HANDOFF]")
                    ? "font-semibold text-danger"
                    : question.includes("[non-blocking]")
                      ? "text-muted"
                      : ""
                }
              >
                {question}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function BulletList({ label, items }: { label: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function FullPlanSectionCard({ section }: { section: FullExecutionPlan["structure"]["h2_sections"][number] }) {
  return (
    <div className="rounded-card border border-line-soft bg-canvas px-3 py-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="text-sm font-semibold text-ink">{section.h2}</p>
        <span className="rounded-full bg-info/10 px-2 py-1 text-xs font-semibold text-info">
          {section.section_priority}
        </span>
      </div>
      <p className="mt-1 text-xs text-muted">
        {section.narrative_role} · {section.structural_layer} · {section.emotional_stage} ·{" "}
        {section.word_count_range} words
      </p>
      <p className="mt-2 text-sm text-ink">{section.purpose}</p>
      <dl className="mt-2 grid gap-2 sm:grid-cols-2">
        <Field label="Content direction" value={section.content_direction} />
        <Field label="Strategic why" value={section.strategic_why} />
        <Field label="Pays off" value={section.pays_off} />
        <Field label="Opens" value={section.opens} />
      </dl>
      {section.h3_subsections.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted">
          {section.h3_subsections.map((h3) => (
            <li key={h3}>{h3}</li>
          ))}
        </ul>
      )}
      {section.required_media.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Required media</p>
          <ul className="mt-1 space-y-1 text-xs text-ink">
            {section.required_media.map((media, index) => (
              <li key={`${media.type}-${index}`}>
                {media.count} × {media.type.replaceAll("_", " ")} ({media.purpose}) —{" "}
                {media.alt_text_direction}
              </li>
            ))}
          </ul>
        </div>
      )}
      {section.field_story_required && (
        <div className="mt-2 rounded-card bg-raised px-3 py-2 text-xs text-ink">
          <p className="font-semibold uppercase tracking-wide text-muted">Field story</p>
          <p className="mt-1">Observation: {section.field_story_required.homeowner_observation}</p>
          <p className="mt-1">Reality: {section.field_story_required.field_reality}</p>
          <p className="mt-1">Translation: {section.field_story_required.mechanism_translation}</p>
        </div>
      )}
      {section.competitor_handling?.address_competitors && (
        <p className="mt-2 text-xs text-muted">
          Competitor handling: {section.competitor_handling.approach?.replaceAll("_", " ") ?? "addressed"}
          {section.competitor_handling.note ? ` — ${section.competitor_handling.note}` : ""}
        </p>
      )}
    </div>
  );
}

function FullPlanDetail({ plan }: { plan: ExecutionPlanItem }) {
  const full = plan.full_plan_payload;
  if (!full) return null;

  return (
    <div className="mt-4 space-y-4 border-t border-line-soft pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold text-accent">Full execution plan</h4>
        {plan.full_plan_generated_at && (
          <span className="text-xs text-muted">
            Generated {new Date(plan.full_plan_generated_at).toLocaleString()}
          </span>
        )}
      </div>

      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Decision axis</p>
        <p className="mt-1 text-sm text-ink">{full.decision_axis}</p>
        <p className="mt-2 text-xs text-muted">
          {full.page_classification} · {full.page_type}/{full.page_subtype.replaceAll("_", " ")} ·
          buyer: {full.buyer_state.primary.replaceAll("_", " ")}
          {full.buyer_state.secondary ? ` + ${full.buyer_state.secondary.replaceAll("_", " ")}` : ""}
        </p>
      </div>

      <dl className="grid gap-4 sm:grid-cols-2">
        <Field label="H1" value={full.structure.h1} />
        <Field label="Canonical URL" value={full.canonical_url ?? "Not resolved"} />
        <Field label="Win vector" value={full.win_vector} />
        <Field label="Content angle" value={full.content_angle} />
        <Field label="Intent verdict" value={full.intent_verdict} />
        <Field
          label="Archetype"
          value={`${full.archetype_primary}${full.archetype_secondary ? ` + ${full.archetype_secondary}` : ""}`}
        />
        <Field
          label="Brand deployment"
          value={`${full.brand_deployment.mode} — ${full.brand_deployment.brands
            .map((brand) => `${brand.name} (${brand.role})`)
            .join(", ")}`}
        />
        <Field label="Bias guardrail" value={full.buyer_state.bias_guardrail} />
      </dl>

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Narrative attack</p>
        <dl className="mt-2 grid gap-3 sm:grid-cols-2">
          <Field label="Starting belief" value={full.narrative_attack.reader_starting_belief} />
          <Field label="Hidden fear" value={full.narrative_attack.reader_hidden_fear} />
          <Field label="Category misunderstanding" value={full.narrative_attack.category_misunderstanding} />
          <Field label="Standard to install" value={full.narrative_attack.standard_to_install} />
          <Field label="Do not overemphasize" value={full.narrative_attack.what_not_to_overemphasize} />
          <Field label="Final belief" value={full.narrative_attack.final_belief} />
        </dl>
      </div>

      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          TL;DR — {full.structure.tldr.purpose.replaceAll("_", " ")}
        </p>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-ink">
          {full.structure.tldr.bullets.map((bullet) => (
            <li key={bullet}>{bullet}</li>
          ))}
        </ol>
        {full.structure.tldr.above_fold_faqs.length > 0 && (
          <ul className="mt-2 space-y-1 text-xs text-ink">
            {full.structure.tldr.above_fold_faqs.map((faq) => (
              <li key={faq.question}>
                <span className="font-semibold">{faq.question}</span> — {faq.answer_direction}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-xs text-muted">{full.structure.tldr.writing_direction}</p>
      </div>

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">H2 structure</p>
        <div className="mt-2 space-y-2">
          {full.structure.h2_sections.map((section, index) => (
            <FullPlanSectionCard key={`${section.h2}-${index}`} section={section} />
          ))}
        </div>
      </div>

      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Narrative rationale</p>
        <p className="mt-1 text-sm text-ink">{full.narrative_rationale.core_argument}</p>
        <ul className="mt-2 space-y-1 text-xs text-muted">
          {full.narrative_rationale.section_progression.map((item) => (
            <li key={item.section_h2}>
              <span className="font-semibold text-ink">{item.section_h2}</span> ({item.role}) —{" "}
              {item.what_it_must_establish}
            </li>
          ))}
        </ul>
      </div>

      {full.keyword_bundle_mapping.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Keyword bundle mapping</p>
          <ul className="mt-2 space-y-1 text-sm text-ink">
            {full.keyword_bundle_mapping.map((theme) => (
              <li key={theme.theme}>
                <span className="font-semibold">{theme.theme}</span> ·{" "}
                {theme.disposition.replaceAll("_", " ")}
                {theme.strategist_added ? " · strategist added" : ""} — {theme.note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {full.competitor_coverage_map.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Competitor coverage</p>
          <ul className="mt-2 space-y-1 text-sm text-ink">
            {full.competitor_coverage_map.map((point, index) => (
              <li key={`${point.point}-${index}`}>
                <span className="font-semibold">{point.disposition.replaceAll("_", " ")}</span> ·{" "}
                {point.point}
                {point.owning_section ? ` → ${point.owning_section}` : ""}
                {point.signal ? ` (signal: ${point.signal})` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Existing content check</p>
        <p className="mt-1 text-sm text-ink">{full.existing_content_check.summary}</p>
        <div className="mt-2 grid gap-3 sm:grid-cols-3">
          <BulletList label="Already owned" items={full.existing_content_check.already_owned} />
          <BulletList
            label="Must not contradict"
            items={full.existing_content_check.must_not_contradict}
          />
          <BulletList
            label="Link instead of explain"
            items={full.existing_content_check.link_instead_of_explain}
          />
        </div>
      </div>

      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Media plan</p>
        <p className="mt-1 text-sm text-ink">{full.media_plan.image_style_note}</p>
        <p className="mt-1 text-xs text-muted">
          {full.media_plan.image_budget.value} images for{" "}
          {full.media_plan.image_budget.target_body_words} body words · page-type floor{" "}
          {full.media_plan.image_budget.page_type_floor} · competitor average{" "}
          {full.media_plan.image_budget.competitor_avg_images}
        </p>
        <ul className="mt-2 space-y-1 text-xs text-ink">
          {full.media_plan.images_required.map((image) => (
            <li key={image.id}>
              {image.id}: {image.count} × {image.type.replaceAll("_", " ")} in{" "}
              {image.placement_section} ({image.purpose}) — {image.alt_text_direction}
            </li>
          ))}
        </ul>
      </div>

      <details className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-muted">
          Citations, schema, trust, CTA, links and execution targets
        </summary>
        <div className="mt-3 space-y-3 text-sm text-ink">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">
              Citation blocks (minimum {full.citation_intent_map.minimum_required})
            </p>
            <ul className="mt-1 space-y-1">
              {full.citation_intent_map.blocks.map((block) => (
                <li key={block.id}>
                  {block.id} · {block.type} · {block.location} — {block.plain_language_statement}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">Schema plan</p>
            <ul className="mt-1 space-y-1">
              {full.schema_plan.required_schemas.map((schema) => (
                <li key={`${schema.type}-${schema.placement}`}>
                  {schema.type} at {schema.placement}: {schema.purpose}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">
              Trust callouts (minimum {full.trust_callout_plan.minimum_required})
            </p>
            <ul className="mt-1 space-y-1">
              {full.trust_callout_plan.points.map((point) => (
                <li key={point.id}>
                  {point.id} · {point.placement} · {point.type.replaceAll("_", " ")} —{" "}
                  {point.content_direction}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">CTA plan</p>
            <p className="mt-1">
              Primary: {full.cta_plan.primary_cta.type} / {full.cta_plan.primary_cta.intent} at{" "}
              {full.cta_plan.primary_cta.placement} —{" "}
              {full.cta_plan.primary_cta.language_direction}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">Execution targets</p>
            <p className="mt-1">
              {full.execution_targets.word_count_min}–{full.execution_targets.word_count_max} words ·
              trust {full.execution_targets.trust_level} · min citations{" "}
              {full.execution_targets.min_citation_blocks} · min trust points{" "}
              {full.execution_targets.min_trust_points} · min CTAs{" "}
              {full.execution_targets.min_ctas}
            </p>
            <p className="mt-1 text-xs text-muted">{full.execution_targets.page_type_compliance}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">
              Internal links (minimum {full.internal_linking_plan.minimum_required})
            </p>
            <ul className="mt-1 space-y-1">
              {full.internal_linking_plan.links.map((link, index) => (
                <li key={`${link.target_url}-${index}`}>
                  {link.anchor_text} → {link.target_url} ({link.placement}) — {link.purpose}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">Required entities</p>
            <ul className="mt-1 space-y-1">
              {full.entity_enforcement.required_entities.map((entity) => (
                <li key={`${entity.name}-${entity.placement}`}>
                  {entity.name} ({entity.type}) at {entity.placement} — {entity.reason}
                </li>
              ))}
            </ul>
          </div>
          {full.honesty_constraints.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                Honesty constraints
              </p>
              <ul className="mt-1 space-y-1">
                {full.honesty_constraints.map((constraint) => (
                  <li key={constraint.topic}>
                    {constraint.topic}: {constraint.internal_truth} → {constraint.public_handling}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </details>

      {full.faq_section.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            FAQ questions (sourced, not written — Doc 354/SOT pending)
          </p>
          <ul className="mt-2 space-y-1 text-sm text-ink">
            {full.faq_section.map((faq) => (
              <li key={faq.question}>
                <span className="font-semibold">{faq.question}</span> · source: {faq.source} —{" "}
                {faq.answer_direction}
                {faq.strategist_added ? " · strategist added" : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      <BulletList label="Prohibited moves" items={full.prohibited_moves} />

      {full.doctrine_gaps.length > 0 && (
        <div className="rounded-card border border-warning/40 bg-warning/10 px-3 py-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-warning">Doctrine gaps</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink">
            {full.doctrine_gaps.map((gap) => (
              <li key={gap}>{gap}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function ApprovalActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const { user } = useAuth();
  const { mutate } = useSWRConfig();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmPageMap, setConfirmPageMap] = useState(false);

  if (user?.role !== "admin") return null;

  const unresolved =
    plan.page_map_status === "review_required" ||
    plan.page_map_status === "cannibalization_risk";
  const alreadyDecided =
    plan.human_approval_status === "approved" || plan.human_approval_status === "rejected";

  async function act(action: "approve" | "reject") {
    setBusy(true);
    setError(null);
    try {
      await approveExecutionPlanSkeleton(runId, plan.execution_plan_id, action, {
        page_map_confirmed: action === "approve" && unresolved ? confirmPageMap : false,
        reasons: action === "reject" ? ["Rejected from the Execution Plan UI."] : undefined,
      });
      await mutate(`/api/analysis/runs/${runId}/execution-plans`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4 border-t border-line-soft pt-3">
      {unresolved && !alreadyDecided && (
        <label className="mb-3 flex items-start gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="mt-1"
            checked={confirmPageMap}
            onChange={(event) => setConfirmPageMap(event.target.checked)}
          />
          <span>
            I have reviewed the Page Map finding and confirm the canonical URL for this
            skeleton. This is required because the Page Map status is unresolved.
          </span>
        </label>
      )}
      {error && (
        <p role="alert" className="mb-2 text-sm text-danger">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="primary"
          size="sm"
          loading={busy}
          disabled={busy || alreadyDecided || (unresolved && !confirmPageMap)}
          onClick={() => act("approve")}
        >
          Approve skeleton
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={busy || alreadyDecided}
          onClick={() => act("reject")}
        >
          Reject
        </Button>
      </div>
    </div>
  );
}

function FullPlanGenerationActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const { mutate } = useSWRConfig();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function generate() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await generateExecutionPlanFull(runId, plan.execution_plan_id);
      if (result.outcome === "generated") {
        setNotice("Full plan generated. Review it, then approve or reject it below.");
      } else if (result.outcome === "rejected") {
        setNotice(
          "The full plan was rejected by Doc 153 checks. Fix the inputs or regenerate after reviewing the errors below.",
        );
      } else {
        setNotice(
          "Full plan generation was unavailable. The skeleton approval is unchanged; retry when the LLM is available.",
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Full plan generation failed.");
    } finally {
      setBusy(false);
      await mutate(`/api/analysis/runs/${runId}/execution-plans`);
    }
  }

  return (
    <div className="mt-4 border-t border-line-soft pt-3">
      <p className="text-sm text-muted">
        The skeleton is approved. Generate the Doc 153 Phase 2 full plan from this checkpoint.
      </p>
      {busy && (
        <p role="status" className="mt-2 text-sm text-muted">
          Generating in the background. This usually takes a few minutes; you can leave this page.
        </p>
      )}
      {notice && (
        <p role="status" className="mt-2 text-sm text-ink">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}
      <Button
        type="button"
        variant="primary"
        size="sm"
        className="mt-3"
        loading={busy}
        disabled={busy}
        onClick={generate}
      >
        Generate full plan
      </Button>
    </div>
  );
}

function FullPlanApprovalActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const { mutate } = useSWRConfig();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function act(action: "approve" | "reject") {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await approveExecutionPlanFull(runId, plan.execution_plan_id, action, {
        reasons: action === "reject" ? ["Rejected from the Execution Plan UI."] : undefined,
      });
      setNotice(
        action === "approve"
          ? "Full plan approved. Start the writer draft from this plan below."
          : "Full plan rejected. The plan is back at skeleton_approved so it can be regenerated.",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Full plan approval failed.");
    } finally {
      setBusy(false);
      await mutate(`/api/analysis/runs/${runId}/execution-plans`);
    }
  }

  return (
    <div className="mt-4 border-t border-line-soft pt-3">
      <p className="text-sm text-muted">
        Approving this full plan is the writer-handoff gate; rejecting returns it to{" "}
        <span className="font-mono text-xs">skeleton_approved</span> for regeneration.
      </p>
      {notice && (
        <p role="status" className="mt-2 text-sm text-ink">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          type="button"
          variant="primary"
          size="sm"
          loading={busy}
          disabled={busy}
          onClick={() => act("approve")}
        >
          Approve full plan
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={busy}
          onClick={() => act("reject")}
        >
          Reject full plan
        </Button>
      </div>
    </div>
  );
}

function StartWriterActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const result = await createJobFromExecutionPlan(runId, plan.execution_plan_id);
      setJobId(result.job_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The writer job could not be started.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4 border-t border-line-soft pt-3">
      <p className="text-sm text-muted">
        The full plan is approved. Starting the writer skips routing and hands this plan
        to the writer, then the auditor, unchanged.
      </p>
      {jobId ? (
        <p role="status" className="mt-2 text-sm text-ink">
          Writer job started.{" "}
          <Link
            href={`/jobs/${jobId}`}
            className="font-semibold text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            Open the job
          </Link>
        </p>
      ) : (
        <div className="mt-3">
          <Button type="button" variant="primary" size="sm" loading={busy} disabled={busy} onClick={start}>
            Start writer draft
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

function PlanWorkflowActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const { user } = useAuth();
  if (!user) return null;

  if (plan.plan_status === "approved") {
    return user.role === "admin" || user.role === "writer" ? (
      <StartWriterActions runId={runId} plan={plan} />
    ) : null;
  }
  if (user.role !== "admin") return null;

  if (plan.plan_status === "skeleton") {
    return <ApprovalActions runId={runId} plan={plan} />;
  }
  if (plan.plan_status === "skeleton_approved") {
    return <FullPlanGenerationActions runId={runId} plan={plan} />;
  }
  if (plan.plan_status === "pending_sot") {
    return <FullPlanApprovalActions runId={runId} plan={plan} />;
  }
  return null;
}

export function AnalysisExecutionPlans({ runId }: { runId: string | null }) {
  const plans = useExecutionPlans(runId);
  const pageMap = useRunPageMap(runId);
  const pageMapStatuses = pageMap.data ? Object.entries(pageMap.data.status_counts) : [];
  const pageMapDomains = pageMap.data ? Object.entries(pageMap.data.domain_summary) : [];

  return (
    <section id="execution-plan-section" className="panel border-l-4 border-accent px-5 py-5" aria-labelledby="execution-plan-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="execution-plan-heading" className="text-sm font-semibold text-accent">
            Execution Plans
          </h2>
          <p className="mt-1 text-sm text-muted">
            Doc 153 plans: Phase 1 skeletons grounded in approved Strategic Directives and matched against the Page Map, then Phase 2 full plans generated only from an approved skeleton. Both stages require human approval before writer handoff.
          </p>
          {pageMap.error ? (
            <p className="mt-2 text-xs text-muted">Page Map coverage could not be loaded.</p>
          ) : pageMapStatuses.length > 0 ? (
            <p className="mt-2 text-xs text-muted">
              Page Map: {pageMapStatuses.map(([status, count]) => `${count} ${status.replaceAll("_", " ")}`).join(" · ")}
              {pageMapDomains.length > 0
                ? ` · ${pageMapDomains.map(([domain, count]) => `${domain} (${count} pages)`).join(", ")}`
                : ""}
            </p>
          ) : null}
        </div>
        {plans.data && (
          <span className="rounded-full bg-accent/10 px-2 py-1 text-xs font-semibold text-accent">
            {plans.data.status}
          </span>
        )}
      </div>

      {plans.isLoading && !plans.data ? (
        <div className="mt-4 flex justify-center py-5"><Spinner /></div>
      ) : plans.error ? (
        <p role="alert" className="mt-3 text-sm text-danger">Execution Plans could not be loaded.</p>
      ) : !plans.data || plans.data.status === "unavailable" ? (
        <p className="mt-3 text-sm text-muted">Execution Plans will appear after Strategic Directive generation.</p>
      ) : plans.data.status === "rejected" || !plans.data.batch ? (
        <div className="mt-3 rounded-card border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-ink">
          <p className="font-semibold">No validated Execution Plan is available.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {plans.data.validation_errors.map((error, index) => (
              <li key={index}>{error.msg ?? error.message ?? "Validation failed."}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          {plans.data.status === "partial" && (
            <p role="status" className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-ink">
              Deterministic fallback plans are shown. Human approval, evidence validation, and Page Map confirmation remain required before writer handoff.
            </p>
          )}
          <div className="mt-4 space-y-4">
            {plans.data.batch.plans.map((plan) => (
              <article key={plan.execution_plan_id} className="rounded-card border border-line-soft bg-canvas px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      {plan.page_type} · {plan.page_subtype.replaceAll("_", " ")} · {plan.plan_status.replaceAll("_", " ")}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-ink">{plan.keyword}</h3>
                  </div>
                  <div className="flex flex-wrap items-center justify-end gap-2">
                    <PageMapBadge status={plan.page_map_status} />
                    <ApprovalBadge status={plan.human_approval_status} />
                    {plan.requires_human_review && (
                      <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">Review required</span>
                    )}
                  </div>
                </div>

                <dl className="mt-3 grid gap-3 sm:grid-cols-4">
                  <Field label="Brand" value={plan.brand} />
                  <Field label="Deployment" value={plan.brand_deployment_mode} />
                  <Field label="Canonical URL" value={plan.canonical_url ?? "Not resolved"} />
                  <Field label="Confidence" value={`${Math.round(plan.confidence * 100)}%`} />
                </dl>

                {plan.rejection_reasons.length > 0 && (
                  <div className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-warning">Rejection reasons</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink">
                      {plan.rejection_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <SkeletonDetail plan={plan} />

                {plan.full_plan_payload && <FullPlanDetail plan={plan} />}

                {plan.full_plan_validation_errors && plan.full_plan_validation_errors.length > 0 && (
                  <div
                    role="alert"
                    className="mt-4 rounded-card border border-danger/40 bg-danger/10 px-3 py-2"
                  >
                    <p className="text-xs font-semibold uppercase tracking-wide text-danger">
                      Full plan errors (Phase 2)
                    </p>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink">
                      {plan.full_plan_validation_errors.map((error, index) => (
                        <li key={index}>
                          {error.msg ?? error.message ?? "Validation failed."}
                          {error.loc && error.loc.length > 0 ? ` (${error.loc.join(".")})` : ""}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {runId && <PlanWorkflowActions runId={runId} plan={plan} />}
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

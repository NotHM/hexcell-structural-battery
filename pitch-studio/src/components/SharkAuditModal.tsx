import React, { useState } from 'react';
import { CheckCircle2, ExternalLink, ShieldCheck, X } from 'lucide-react';
import { SHARK_PHD_AUDIT_FIXES } from '../data/fallbackData';
import type { AuditResolutionItem } from '../types/pitch';

export interface SharkAuditModalProps {
  open: boolean;
  onClose: () => void;
}

const DOMAIN_FILTERS: Array<'All' | AuditResolutionItem['domain']> = [
  'All',
  'Safety & Thermal',
  'Electrical & Code',
  'Structural & Logistics',
  'Chemistry & Biz',
];

export const SharkAuditModal: React.FC<SharkAuditModalProps> = ({ open, onClose }) => {
  const [domain, setDomain] = useState<'All' | AuditResolutionItem['domain']>('All');
  const [severity, setSeverity] = useState<'ALL' | 'P0' | 'P1'>('ALL');

  if (!open) return null;

  const p0Count = SHARK_PHD_AUDIT_FIXES.filter((x) => x.severity === 'P0').length;
  const p1Count = SHARK_PHD_AUDIT_FIXES.filter((x) => x.severity === 'P1').length;

  const filtered = SHARK_PHD_AUDIT_FIXES.filter((item) => {
    if (domain !== 'All' && item.domain !== domain) return false;
    if (severity !== 'ALL' && item.severity !== severity) return false;
    return true;
  });

  return (
    <div
      data-testid="shark-audit-modal"
      className="pointer-events-auto fixed inset-0 z-40 flex items-center justify-center bg-studio-950/80 backdrop-blur-md p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl max-h-full overflow-hidden flex flex-col rounded-2xl border border-slate-700/80 bg-studio-900/95 shadow-2xl shadow-black/80 text-slate-100"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-800 bg-gradient-to-r from-emerald-500/15 via-transparent to-amber-500/15 flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-emerald-300 text-[11px] font-semibold uppercase tracking-wider">
              <ShieldCheck className="w-4 h-4 shrink-0" />
              Adversarial Dual-Panel Audit Remediation (V3 → V4)
            </div>
            <h2 className="mt-0.5 text-lg font-bold text-white leading-tight">
              Shark Tank &amp; PhD Audit Resolution — {p0Count} P0 &amp; {p1Count} P1 Closed
            </h2>
            <p className="text-[11px] text-slate-300 mt-0.5">
              Every fatal flaw raised by the 3 Shark Tank investors &amp; 4 NSF/ARPA-E PhDs is deterministically engineered out in V4.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close audit modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Summary KPI Strip + Filters */}
        <div className="px-5 py-2.5 border-b border-slate-800 bg-studio-950/75 flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <div className="flex items-center gap-1.5 flex-wrap">
            {DOMAIN_FILTERS.map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDomain(d)}
                className={`px-2 py-1 rounded-lg border font-medium transition whitespace-nowrap ${
                  domain === d
                    ? 'border-sky-400/75 bg-sky-500/25 text-sky-100'
                    : 'border-slate-800 bg-studio-900/85 text-slate-400 hover:text-slate-200'
                }`}
              >
                {d}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1 font-mono text-[10px]">
            {(['ALL', 'P0', 'P1'] as const).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSeverity(s)}
                className={`px-2 py-1 rounded-lg border font-semibold transition ${
                  severity === s
                    ? s === 'P0'
                      ? 'border-rose-400/75 bg-rose-500/25 text-rose-200'
                      : s === 'P1'
                        ? 'border-amber-400/75 bg-amber-500/25 text-amber-200'
                        : 'border-emerald-400/75 bg-emerald-500/25 text-emerald-200'
                    : 'border-slate-800 bg-studio-900/85 text-slate-400 hover:text-white'
                }`}
              >
                {s === 'ALL' ? `All (${SHARK_PHD_AUDIT_FIXES.length})` : s === 'P0' ? `P0 (${p0Count})` : `P1 (${p1Count})`}
              </button>
            ))}
          </div>
        </div>

        {/* Scrollable Findings Table */}
        <div className="flex-1 overflow-y-auto px-5 py-3 space-y-2">
          {filtered.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-slate-800/90 bg-studio-950/80 p-2.5 flex items-start gap-2.5 text-xs"
            >
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="font-mono text-[10px] font-bold text-white">{item.id}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded font-mono text-[9px] font-bold border ${
                      item.severity === 'P0'
                        ? 'border-rose-400/60 bg-rose-500/20 text-rose-200'
                        : 'border-amber-400/60 bg-amber-500/20 text-amber-200'
                    }`}
                  >
                    {item.severity}
                  </span>
                  <span className="text-[10px] text-sky-300 font-medium">{item.domain}</span>
                  <span className="ml-auto font-mono text-[10px] text-slate-400">{item.specRef}</span>
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">
                  <span className="text-rose-300/90 font-semibold">V3 Flaw:</span> {item.defect}
                </div>
                <div className="text-[11px] text-emerald-200 mt-0.5 leading-snug">
                  <span className="text-emerald-400 font-semibold">V4 Fix:</span> {item.v4Fix}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Footer Links */}
        <div className="px-5 py-2.5 border-t border-slate-800 bg-studio-950/85 flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <div className="flex items-center gap-3">
            <a
              href="https://github.com/NotHM/hexcell-structural-battery/blob/main/docs/SHARK_TANK_AND_PHD_CRITIQUE.md"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-amber-300 hover:text-amber-200 underline underline-offset-2"
            >
              SHARK_TANK_AND_PHD_CRITIQUE.md <ExternalLink className="w-3 h-3" />
            </a>
            <a
              href="https://github.com/NotHM/hexcell-structural-battery/blob/main/docs/V4_REMEDIATION_SPEC.md"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-sky-300 hover:text-sky-200 underline underline-offset-2"
            >
              V4_REMEDIATION_SPEC.md <ExternalLink className="w-3 h-3" />
            </a>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-white font-semibold transition"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};

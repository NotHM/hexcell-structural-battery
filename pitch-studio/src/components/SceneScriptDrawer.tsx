import React, { useEffect, useMemo, useState } from 'react';
import { Check, Copy, FileText, Terminal, X } from 'lucide-react';

interface SceneIndexMeta {
  file: string;
  title: string;
}

interface SceneIndexEntry {
  file: string;
  id: string;
  title: string;
  order?: number;
  beat_ids?: string[];
  badge?: string;
}

interface ScenesIndex {
  version: string;
  project: string;
  meta: SceneIndexMeta;
  scenes: SceneIndexEntry[];
  detours: SceneIndexEntry[];
  reactions: SceneIndexEntry[];
}

export interface SceneScriptDrawerProps {
  open: boolean;
  activeActId?: string | null;
  activeBeatId?: string | null;
  activeDetourId?: string | null;
  onClose: () => void;
}

function splitMarkdownSections(raw: string): { frontmatter: string; bodyLines: string[] } {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);
  if (!match) {
    return { frontmatter: '', bodyLines: raw.split(/\r?\n/) };
  }
  return { frontmatter: match[1], bodyLines: match[2].split(/\r?\n/) };
}

export const SceneScriptDrawer: React.FC<SceneScriptDrawerProps> = ({
  open,
  activeActId,
  activeBeatId,
  activeDetourId,
  onClose,
}) => {
  const [indexData, setIndexData] = useState<ScenesIndex | null>(null);
  const [selectedFile, setSelectedFile] = useState<string>('');
  const [markdown, setMarkdown] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>('');
  const [copiedKey, setCopiedKey] = useState<string>('');
  const [showFrontmatter, setShowFrontmatter] = useState<boolean>(false);

  // Load scenes/index.json on first open
  useEffect(() => {
    if (!open || indexData) return;
    let cancelled = false;
    fetch('./scenes/index.json', { cache: 'no-cache' })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<ScenesIndex>;
      })
      .then((data) => {
        if (!cancelled) setIndexData(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(`Failed to load scenes/index.json: ${String(err)}`);
      });
    return () => {
      cancelled = true;
    };
  }, [open, indexData]);

  // Select the currently playing scene or detour when opened
  useEffect(() => {
    if (!open || !indexData) return;
    if (activeDetourId) {
      const det = indexData.detours.find((d) => d.id === activeDetourId);
      if (det) {
        setSelectedFile(det.file);
        return;
      }
    }
    if (activeActId) {
      const scene = indexData.scenes.find((s) => s.id === activeActId);
      if (scene) {
        setSelectedFile(scene.file);
        return;
      }
    }
    if (!selectedFile && indexData.scenes[0]) {
      setSelectedFile(indexData.scenes[0].file);
    }
  }, [open, indexData, activeActId, activeDetourId, selectedFile]);

  // Fetch selected Markdown file
  useEffect(() => {
    if (!open || !selectedFile) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    fetch(`./scenes/${selectedFile}`, { cache: 'no-cache' })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      })
      .then((text) => {
        if (!cancelled) {
          setMarkdown(text);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(`Failed to load scenes/${selectedFile}: ${String(err)}`);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, selectedFile]);

  const parsed = useMemo(() => splitMarkdownSections(markdown), [markdown]);

  if (!open) return null;

  const copyText = (key: string, text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedKey(key);
    window.setTimeout(() => setCopiedKey((prev) => (prev === key ? '' : prev)), 1800);
  };

  let currentBeatId = '';

  return (
    <div
      data-testid="scene-script-drawer"
      className="fixed inset-0 z-40 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-4xl max-h-[82vh] flex flex-col rounded-2xl border border-slate-700/80 bg-studio-900/95 shadow-2xl shadow-black/80 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-slate-800 bg-studio-950/90 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <FileText className="w-4 h-4 text-sky-400 shrink-0" />
            <div className="min-w-0">
              <div className="text-sm font-semibold text-white truncate">
                Editable Scene Scripts (.md)
              </div>
              <div className="text-[11px] font-mono text-slate-400 truncate">
                scenes/{selectedFile || '...'}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => copyText('sync', './sync_scenes.sh')}
              className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-sky-400/50 bg-sky-500/15 hover:bg-sky-500/25 text-sky-200 text-[11px] font-mono transition"
              title="Copy incremental voice sync command"
            >
              {copiedKey === 'sync' ? <Check className="w-3 h-3" /> : <Terminal className="w-3 h-3" />}
              ./sync_scenes.sh
            </button>
            <button
              type="button"
              onClick={() => copyText('watch', './sync_scenes.sh --watch')}
              className="hidden md:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-emerald-400/50 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-[11px] font-mono transition"
              title="Copy live watch command"
            >
              {copiedKey === 'watch' ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
              --watch
            </button>
            <button
              type="button"
              onClick={() => copyText('raw', markdown)}
              disabled={!markdown}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-700 bg-studio-900 hover:border-slate-500 text-slate-200 text-[11px] transition disabled:opacity-40"
              title="Copy raw Markdown"
            >
              {copiedKey === 'raw' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
              Copy
            </button>
            <button
              type="button"
              data-testid="scene-script-close-btn"
              onClick={onClose}
              aria-label="Close script viewer"
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* File Picker Bar */}
        <div className="px-4 py-2 border-b border-slate-800 bg-studio-950/75 flex flex-wrap items-center gap-2 text-[11px] shrink-0">
          {indexData ? (
            <>
              <select
                data-testid="scene-script-select"
                value={selectedFile}
                onChange={(e) => setSelectedFile(e.target.value)}
                className="flex-1 min-w-[220px] rounded-lg border border-slate-700 bg-studio-900 px-2.5 py-1.5 text-slate-100 font-mono text-[11px] focus:outline-none focus:border-sky-400"
              >
                <optgroup label="Scenes (Main 6-Act Video)">
                  {indexData.scenes.map((s) => (
                    <option key={s.file} value={s.file}>
                      {s.file} — {s.title}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Metadata & Pronunciation">
                  <option value={indexData.meta.file}>
                    {indexData.meta.file} — {indexData.meta.title}
                  </option>
                </optgroup>
                <optgroup label="Interactive Q&A Detours">
                  {indexData.detours.map((d) => (
                    <option key={d.file} value={d.file}>
                      {d.file} — {d.title}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Calculator Reactions">
                  {indexData.reactions.map((r) => (
                    <option key={r.file} value={r.file}>
                      {r.file} — {r.title}
                    </option>
                  ))}
                </optgroup>
              </select>

              <button
                type="button"
                onClick={() => setShowFrontmatter((v) => !v)}
                className={`px-2.5 py-1.5 rounded-lg border font-medium transition ${
                  showFrontmatter
                    ? 'border-amber-400/70 bg-amber-500/20 text-amber-100'
                    : 'border-slate-700 bg-studio-900 text-slate-300 hover:text-white'
                }`}
              >
                {showFrontmatter ? 'Hide YAML' : 'Show YAML'}
              </button>
            </>
          ) : (
            <span className="text-slate-400">Loading scene index...</span>
          )}
        </div>

        {/* Rendered Markdown Body */}
        <div className="flex-1 overflow-y-auto p-4 space-y-2 text-xs leading-relaxed">
          {error ? (
            <div className="rounded-xl border border-rose-500/60 bg-rose-500/15 p-3 text-rose-200 font-mono">
              {error}
            </div>
          ) : loading ? (
            <div className="text-slate-400 font-mono">Loading scenes/{selectedFile}...</div>
          ) : (
            <>
              {showFrontmatter && parsed.frontmatter && (
                <pre className="rounded-xl border border-slate-800 bg-studio-950/90 p-3 text-[11px] font-mono text-amber-200 overflow-x-auto">
                  {parsed.frontmatter}
                </pre>
              )}

              <div className="space-y-1.5">
                {parsed.bodyLines.map((line, idx) => {
                  const trimmed = line.trim();
                  if (!trimmed) return <div key={idx} className="h-1" />;

                  const beatMatch = trimmed.match(/^##\s+Beat(?:\s+`([^`]+)`)?\s*(?:[—–-]{1,2})\s*@([A-Za-z0-9_]+)/);
                  if (beatMatch) {
                    currentBeatId = beatMatch[1] || '';
                    const isActive = Boolean(activeBeatId && currentBeatId === activeBeatId);
                    return (
                      <div
                        key={idx}
                        className={`mt-3 pt-2 border-t border-slate-800 flex items-center justify-between gap-2 ${
                          isActive ? 'text-emerald-300' : 'text-sky-300'
                        }`}
                      >
                        <span className="font-mono font-semibold text-xs">{trimmed}</span>
                        {isActive && (
                          <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-400/70 text-[10px] font-semibold text-emerald-200">
                            SPEAKING NOW
                          </span>
                        )}
                      </div>
                    );
                  }

                  if (trimmed.startsWith('#')) {
                    return (
                      <div key={idx} className="text-sm font-bold text-white pt-1">
                        {trimmed.replace(/^#+\s*/, '')}
                      </div>
                    );
                  }

                  if (trimmed.startsWith('>')) {
                    return (
                      <div
                        key={idx}
                        className="pl-3 border-l-2 border-slate-700 text-slate-400 italic text-[11px]"
                      >
                        {trimmed.replace(/^>\s?/, '')}
                      </div>
                    );
                  }

                  if (trimmed.startsWith('<!--')) {
                    return (
                      <div
                        key={idx}
                        className="font-mono text-[10px] text-slate-500 bg-studio-950/75 border border-slate-800/80 rounded px-2 py-0.5 overflow-x-auto"
                      >
                        {trimmed}
                      </div>
                    );
                  }

                  if (trimmed.startsWith('|')) {
                    return (
                      <div
                        key={idx}
                        className="font-mono text-[11px] text-slate-300 whitespace-pre overflow-x-auto"
                      >
                        {trimmed}
                      </div>
                    );
                  }

                  const isActiveProse = Boolean(activeBeatId && currentBeatId === activeBeatId);
                  return (
                    <p
                      key={idx}
                      className={`rounded-lg px-2.5 py-1.5 text-sm leading-snug ${
                        isActiveProse
                          ? 'bg-emerald-500/15 border border-emerald-400/40 text-white'
                          : 'bg-studio-950/75 border border-slate-800 text-slate-100'
                      }`}
                    >
                      {trimmed}
                    </p>
                  );
                })}
              </div>
            </>
          )}
        </div>

        {/* Footer tip */}
        <div className="px-4 py-2 border-t border-slate-800 bg-studio-950/90 text-[11px] text-slate-400 flex items-center justify-between gap-2 shrink-0">
          <span>
            Read-only preview. Edit <code className="text-sky-300">scenes/{selectedFile || '*.md'}</code> on disk, then run{' '}
            <code className="text-emerald-300">./sync_scenes.sh</code> to re-voice only changed beats.
          </span>
          <span className="font-mono text-[10px] text-slate-500 shrink-0">
            v{indexData?.version || '4.0.0'}
          </span>
        </div>
      </div>
    </div>
  );
};

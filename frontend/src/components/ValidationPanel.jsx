import { useState } from 'react';
import { AlertTriangle, Check, CheckCircle2, Loader2, PenLine } from 'lucide-react';
import { ANALYSIS_STAGES } from '../hooks/useAnalysisProgress';
import { formatCategory } from '../utils/formatters';

const STATUS_BADGE = {
  draft: {
    label: 'Borrador',
    classes: 'text-[#57534E] dark:text-[#A8A29E]',
  },
  awaiting_confirmation: {
    label: 'Pendiente de revisión docente',
    classes: 'text-[#C2410C] dark:text-amber-300',
  },
  confirmed: {
    label: 'Evidencia validada',
    classes:
      'border border-[#B2DFDB] bg-[#E0F2F1] px-2.5 py-0.5 text-[#0F6E73] dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300',
  },
};

export default function ValidationPanel({
  assessment,
  onConfirmAssessment,
  onRecoverWithText,
  onGoToWorksheet,
  isConfirming,
  isAnalyzing = false,
  analysisStageIndex = 0,
}) {
  const [selectedIndexes, setSelectedIndexes] = useState(() =>
    assessment?.findings ? assessment.findings.map((_, idx) => idx) : []
  );
  const [teacherNotes, setTeacherNotes] = useState(
    () => assessment?.teacher_notes || ''
  );

  if (isAnalyzing) {
    const progressPercent = Math.round(
      ((analysisStageIndex + 1) / ANALYSIS_STAGES.length) * 100
    );

    return (
      <div className="max-w-2xl py-4" role="status" aria-live="polite">
        <div className="flex items-center gap-3">
          <Loader2 className="h-5 w-5 animate-spin text-[#0F6E73] dark:text-teal-300" />
          <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
            Analizando evidencias
          </h2>
        </div>
        <p className="mt-2 text-sm leading-relaxed text-[#57534E] dark:text-[#A8A29E]">
          Estamos procesando la muestra del estudiante para preparar las observaciones pedagógicas.
        </p>

        <div className="mt-5 h-1.5 w-full overflow-hidden bg-[#E2DDD4] dark:bg-[#2E2924]">
          <div
            className="h-full bg-[#0F6E73] transition-all duration-500 ease-out dark:bg-teal-400"
            style={{ width: `${progressPercent}%` }}
          />
        </div>

        <hr className="my-6 border-[#E2DDD4] dark:border-[#2E2924]" />

        <ol className="space-y-4 text-sm">
          {ANALYSIS_STAGES.map((stage, idx) => {
            const isCompleted = idx < analysisStageIndex;
            const isCurrent = idx === analysisStageIndex;

            return (
              <li
                key={stage.label}
                className={`border-l-4 pl-4 transition-opacity ${
                  isCurrent
                    ? 'border-[#0F6E73] text-[#1C1917] dark:border-teal-400 dark:text-[#FAF7F2]'
                    : isCompleted
                    ? 'border-[#0F6E73]/50 text-[#1C1917] dark:border-teal-700 dark:text-[#FAF7F2]'
                    : 'border-[#E2DDD4] text-[#57534E] opacity-55 dark:border-[#2E2924] dark:text-[#A8A29E]'
                }`}
              >
                <div className="flex items-center gap-2">
                  {isCompleted && (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-[#0F6E73] dark:text-teal-400" />
                  )}
                  {isCurrent && (
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#0F6E73] dark:text-teal-300" />
                  )}
                  <span className="font-serif font-semibold">{stage.label}</span>
                </div>
                <p className="mt-0.5 text-xs text-[#57534E] dark:text-[#A8A29E]">
                  {stage.detail}
                </p>
              </li>
            );
          })}
        </ol>

        <div className="mt-8 space-y-3 animate-pulse" aria-hidden="true">
          <div className="h-3 w-40 bg-[#E2DDD4] dark:bg-[#2E2924]" />
          <div className="h-16 w-full bg-[#EFECE6] dark:bg-[#1E1B18]" />
          <div className="h-16 w-full bg-[#EFECE6] dark:bg-[#1E1B18]" />
        </div>
      </div>
    );
  }

  if (!assessment) {
    return (
      <div className="max-w-2xl py-4">
        <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Mesa de revisión docente
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-[#57534E] dark:text-[#A8A29E]">
          Envía una muestra desde la columna de captura para revisar las observaciones pedagógicas y sus referencias antes de generar la ficha PDF.
        </p>

        <hr className="my-6 border-[#E2DDD4] dark:border-[#2E2924]" />

        <ol className="space-y-4 text-sm text-[#1C1917] dark:text-[#FAF7F2]">
          <li className="border-l-4 border-[#0F6E73] pl-4">
            <span className="font-serif font-semibold">1. Captura la evidencia</span>
            <p className="mt-0.5 text-xs text-[#57534E] dark:text-[#A8A29E]">
              Texto escrito, foto del cuaderno (JPG/PNG) o audio de lectura (MP3).
            </p>
          </li>
          <li className="border-l-4 border-[#E2DDD4] pl-4 dark:border-[#2E2924]">
            <span className="font-serif font-semibold">2. Valida los hallazgos</span>
            <p className="mt-0.5 text-xs text-[#57534E] dark:text-[#A8A29E]">
              Confirma únicamente las observaciones que coinciden con tu criterio docente.
            </p>
          </li>
          <li className="border-l-4 border-[#E2DDD4] pl-4 dark:border-[#2E2924]">
            <span className="font-serif font-semibold">3. Genera y previsualiza la ficha</span>
            <p className="mt-0.5 text-xs text-[#57534E] dark:text-[#A8A29E]">
              Crea el PDF adaptado en la sección Fichas PDF y realiza el seguimiento.
            </p>
          </li>
        </ol>
      </div>
    );
  }

  const badge = STATUS_BADGE[assessment.status] || STATUS_BADGE.draft;
  const isConfirmed = assessment.status === 'confirmed';
  const showUnreadableAlert =
    (assessment.warnings?.length > 0) ||
    assessment.unreadable_drawing_detected ||
    (assessment.findings?.length === 0 && !isConfirmed);

  function toggleFinding(index) {
    if (isConfirmed) return;
    setSelectedIndexes((prev) =>
      prev.includes(index) ? prev.filter((i) => i !== index) : [...prev, index]
    );
  }

  async function handleConfirm(e) {
    e.preventDefault();
    const decisions = (assessment.findings || []).map((_, idx) => ({
      index: idx,
      action: selectedIndexes.includes(idx) ? 'approve' : 'discard',
    }));
    await onConfirmAssessment(assessment.id, {
      decisions,
      teacher_notes: teacherNotes.trim() || 'Revisado por docente',
    });
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
            Observaciones pedagógicas
          </h2>
          <p className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
            Sesión del {new Date(assessment.created_at).toLocaleDateString('es-ES')}
          </p>
        </div>

        <span className={`text-xs font-semibold ${badge.classes}`}>
          ● {badge.label}
        </span>
      </div>

      <hr className="border-[#E2DDD4] dark:border-[#2E2924]" />

      {showUnreadableAlert && (
        <div
          role="alert"
          className="border-l-4 border-[#C2410C] bg-[#FFEDD5] p-4 text-[#1C1917]"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#C2410C]" />
            <div className="flex-1 text-xs leading-relaxed">
              <p className="font-serif text-sm font-semibold text-[#C2410C]">
                Imagen o dibujo sin texto legible
              </p>
              <p className="mt-1 text-[#57534E]">
                La muestra visual adjunta no contiene escritura alfabética suficiente para extraer observaciones de lectoescritura. Te sugerimos subir una foto más nítida o añadir una transcripción manual.
              </p>
              {onRecoverWithText && (
                <button
                  type="button"
                  onClick={onRecoverWithText}
                  className="mt-3 inline-flex items-center gap-1.5 bg-[#C2410C] px-3.5 py-1.5 text-xs font-medium text-white transition hover:opacity-90 cursor-pointer"
                >
                  <PenLine className="h-3.5 w-3.5" />
                  Escribir transcripción manual
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {assessment.findings?.length > 0 ? (
        <form onSubmit={handleConfirm} className="space-y-6">
          <div className="space-y-6">
            {assessment.findings.map((finding, idx) => {
              const checked = selectedIndexes.includes(idx);
              return (
                <article
                  key={`${finding.category}-${idx}`}
                  onClick={() => toggleFinding(idx)}
                  className={`border-l-4 pl-5 transition ${
                    checked
                      ? 'border-[#0F6E73]'
                      : 'border-[#E2DDD4] opacity-60 dark:border-[#2E2924]'
                  } ${isConfirmed ? 'cursor-default' : 'cursor-pointer'}`}
                >
                  <div className="flex items-start gap-3.5">
                    <button
                      type="button"
                      role="checkbox"
                      aria-checked={checked}
                      disabled={isConfirmed}
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleFinding(idx);
                      }}
                      className={`mt-1 flex h-4.5 w-4.5 shrink-0 items-center justify-center border transition ${
                        checked
                          ? 'border-[#0F6E73] bg-[#0F6E73] text-white'
                          : 'border-[#57534E] bg-transparent'
                      }`}
                    >
                      {checked && <Check className="h-3 w-3 stroke-[2.5]" />}
                    </button>

                    <div className="min-w-0 flex-1 space-y-2">
                      <h3 className="font-serif text-base font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
                        {formatCategory(finding.category)}
                      </h3>
                      <p className="text-sm leading-relaxed text-[#1C1917] dark:text-[#E7E5E4]">
                        {finding.observation}
                      </p>

                      {finding.source_refs?.length > 0 && (
                        <blockquote className="border-l-2 border-[#D6CEC2] pl-3 font-serif text-xs italic text-[#57534E] dark:border-[#3A342E] dark:text-[#A8A29E]">
                          Referencia: {finding.source_refs.join(' · ')}
                        </blockquote>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>

          <hr className="border-[#E2DDD4] dark:border-[#2E2924]" />

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Notas del docente
            </label>
            <textarea
              rows={2}
              disabled={isConfirmed}
              value={teacherNotes}
              onChange={(e) => setTeacherNotes(e.target.value)}
              placeholder="Anota aquí tus observaciones tras revisar la muestra..."
              className="w-full border-b border-[#D6CEC2] bg-[#EFECE6]/60 px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] disabled:opacity-70 focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#FAF7F2]"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
            <p className="text-[11px] text-[#57534E] dark:text-[#A8A29E]">
              Observaciones de desempeño pedagógico; no constituyen diagnóstico clínico.
            </p>

            {!isConfirmed ? (
              <button
                type="submit"
                disabled={isConfirming || selectedIndexes.length === 0}
                className="inline-flex items-center gap-2 bg-[#0F6E73] px-5 py-2.5 text-sm font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] disabled:opacity-50 cursor-pointer"
              >
                <CheckCircle2 className="h-4 w-4" />
                {isConfirming
                  ? 'Confirmando...'
                  : `Confirmar hallazgos (${selectedIndexes.length})`}
              </button>
            ) : (
              <div className="flex items-center gap-4">
                <span className="inline-flex items-center gap-1.5 border border-[#B2DFDB] bg-[#E0F2F1] px-2.5 py-0.5 text-xs font-semibold text-[#0F6E73] dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300">
                  <CheckCircle2 className="h-4 w-4" />
                  Validada por docente
                </span>
                {onGoToWorksheet && (
                  <button
                    type="button"
                    onClick={onGoToWorksheet}
                    className="bg-[#0F6E73] px-4 py-2 text-xs font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] cursor-pointer"
                  >
                    Ir a Fichas PDF →
                  </button>
                )}
              </div>
            )}
          </div>
        </form>
      ) : (
        <p className="py-4 text-sm text-[#57534E] dark:text-[#A8A29E]">
          No se extrajeron hallazgos en esta evaluación.
        </p>
      )}
    </div>
  );
}

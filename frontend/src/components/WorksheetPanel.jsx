import { useEffect, useState } from 'react';
import { CheckCircle2, Eye, FileDown, FilePlus2, Loader2, X } from 'lucide-react';
import {
  WORKSHEET_STAGES,
  useAnalysisProgress,
} from '../hooks/useAnalysisProgress';
import { formatCategory } from '../utils/formatters';

const INSTRUCTION_PRESETS = [
  'Incluir espacio para observaciones',
  'Práctica de sílabas trabadas',
  'Lectura guiada en voz alta',
];

export default function WorksheetPanel({
  student,
  assessment,
  worksheets,
  assessments,
  onGenerateWorksheet,
  onDownloadWorksheet,
  isGenerating,
  isDownloading,
}) {
  const [instructions, setInstructions] = useState(
    'Incluir espacio para observaciones'
  );
  const [previewWorksheet, setPreviewWorksheet] = useState(null);
  const stageIndex = useAnalysisProgress(isGenerating, WORKSHEET_STAGES.length);

  const canGenerate = assessment?.status === 'confirmed';

  useEffect(() => {
    if (!previewWorksheet) return;
    function onKeyDown(e) {
      if (e.key === 'Escape') setPreviewWorksheet(null);
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [previewWorksheet]);

  async function handleGenerate(e) {
    e.preventDefault();
    if (!canGenerate) return;
    await onGenerateWorksheet(assessment.id, {
      instructions: instructions.trim() || 'Incluir espacio para observaciones',
    });
  }

  const previewAssessment = previewWorksheet
    ? assessments?.find((a) => a.id === previewWorksheet.assessment_id) || assessment
    : null;

  return (
    <div className="mx-auto max-w-4xl space-y-8 px-6 py-8 lg:px-10">
      <div className="border-b border-[#E2DDD4] pb-5 dark:border-[#2E2924]">
        <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Fichas PDF · {student?.display_name || 'Alumno'}
        </h2>
        <p className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
          {canGenerate
            ? 'Genera una nueva ficha imprimible a partir de la evaluación validada o consulta el repositorio del estudiante.'
            : 'Para generar una nueva ficha, valida primero una evaluación en el Cuaderno de Aula.'}
        </p>
      </div>

      {/* Generación */}
      <form onSubmit={handleGenerate} className="space-y-4">
        <div>
          <label className="mb-1.5 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
            Indicaciones pedagógicas para la nueva ficha
          </label>
          <input
            type="text"
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            disabled={!canGenerate}
            placeholder="Ej. Incluir espacio para observaciones"
            className="w-full border-b border-[#D6CEC2] bg-[#EFECE6]/60 px-3 py-2.5 text-sm text-[#1C1917] placeholder:text-[#A8A29E] disabled:opacity-50 focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#FAF7F2]"
          />
          <div className="mt-2.5 flex flex-wrap gap-4">
            {INSTRUCTION_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                disabled={!canGenerate}
                onClick={() => setInstructions(preset)}
                className="text-xs text-[#57534E] underline decoration-[#D6CEC2] underline-offset-4 hover:text-[#0F6E73] disabled:opacity-40 dark:text-[#A8A29E] cursor-pointer"
              >
                + {preset}
              </button>
            ))}
          </div>
        </div>

        <button
          type="submit"
          disabled={!canGenerate || isGenerating}
          className={`inline-flex items-center gap-2 bg-[#0F6E73] px-5 py-2.5 text-sm font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] cursor-pointer ${
            isGenerating
              ? 'disabled:cursor-wait disabled:opacity-90'
              : 'disabled:cursor-not-allowed disabled:opacity-45'
          }`}
        >
          {isGenerating ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>{WORKSHEET_STAGES[stageIndex]?.label || 'Generando ficha PDF...'}</span>
            </>
          ) : (
            <>
              <FilePlus2 className="h-4 w-4" />
              <span>Generar ficha PDF</span>
            </>
          )}
        </button>

        {isGenerating && (
          <div
            role="status"
            aria-live="polite"
            className="space-y-3 border-l-4 border-[#0F6E73] bg-[#EFECE6]/70 p-4 dark:border-teal-400 dark:bg-[#1E1B18]"
          >
            <div className="flex items-center justify-between text-xs font-medium text-[#0F6E73] dark:text-teal-300">
              <span>
                Paso {stageIndex + 1} de {WORKSHEET_STAGES.length}
              </span>
              <span>
                {Math.round(((stageIndex + 1) / WORKSHEET_STAGES.length) * 100)}%
              </span>
            </div>

            <div className="h-1.5 w-full overflow-hidden bg-[#D6CEC2] dark:bg-[#2E2924]">
              <div
                className="h-full bg-[#0F6E73] transition-all duration-500 ease-out dark:bg-teal-400"
                style={{
                  width: `${((stageIndex + 1) / WORKSHEET_STAGES.length) * 100}%`,
                }}
              />
            </div>

            <ol className="grid gap-2 pt-1 sm:grid-cols-2">
              {WORKSHEET_STAGES.map((stage, idx) => {
                const isCompleted = idx < stageIndex;
                const isCurrent = idx === stageIndex;
                return (
                  <li
                    key={stage.label}
                    className={`flex items-start gap-2 text-xs transition-opacity ${
                      isCurrent
                        ? 'font-medium text-[#1C1917] dark:text-[#FAF7F2]'
                        : isCompleted
                        ? 'text-[#0F6E73] dark:text-teal-300'
                        : 'text-[#57534E] opacity-55 dark:text-[#A8A29E]'
                    }`}
                  >
                    {isCompleted ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    ) : isCurrent ? (
                      <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-[#0F6E73] dark:text-teal-300" />
                    ) : (
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-current" />
                    )}
                    <div>
                      <p>{stage.label}</p>
                      {isCurrent && (
                        <p className="mt-0.5 text-[11px] font-normal text-[#57534E] dark:text-[#A8A29E]">
                          {stage.detail}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
      </form>

      <hr className="border-[#E2DDD4] dark:border-[#2E2924]" />

      {/* Repositorio de fichas del estudiante */}
      <section className="space-y-3">
        <h3 className="font-serif text-lg font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Repositorio de fichas ({worksheets?.length || 0})
        </h3>

        {!worksheets || worksheets.length === 0 ? (
          <p className="py-4 text-sm text-[#57534E] dark:text-[#A8A29E]">
            Este estudiante aún no tiene fichas generadas.
          </p>
        ) : (
          <ul className="divide-y divide-[#E2DDD4] dark:divide-[#2E2924]">
            {worksheets.map((ws) => (
              <li
                key={ws.id}
                className="flex flex-wrap items-center justify-between gap-4 py-4"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex items-center gap-1 border border-[#B2DFDB] bg-[#E0F2F1] px-2.5 py-0.5 text-xs font-semibold text-[#0F6E73] dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {ws.status === 'ready' ? 'Lista' : 'Pendiente'}
                    </span>
                    <span className="text-xs text-[#57534E] dark:text-[#A8A29E]">
                      {new Date(ws.created_at).toLocaleString('es-ES')}
                    </span>
                  </div>
                  <p className="mt-1 font-serif text-base font-medium text-[#1C1917] dark:text-[#FAF7F2]">
                    {ws.plan?.instructions || ws.instructions || 'Ficha personalizada de lectoescritura'}
                  </p>
                </div>

                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={() => setPreviewWorksheet(ws)}
                    className="inline-flex items-center gap-1.5 border border-[#D6CEC2] bg-[#EFECE6] px-3.5 py-2 text-xs font-medium text-[#1C1917] transition hover:bg-[#E5DFD5] dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#FAF7F2] cursor-pointer"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Previsualizar
                  </button>

                  <button
                    type="button"
                    disabled={ws.status !== 'ready' || isDownloading}
                    onClick={() => onDownloadWorksheet(ws.id)}
                    className="inline-flex items-center gap-1.5 bg-[#0F6E73] px-3.5 py-2 text-xs font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] disabled:opacity-45 cursor-pointer"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Descargar PDF
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Visor / Modal de Previsualización de Ficha */}
      {previewWorksheet && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Vista previa de ficha PDF"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C1917]/50 p-4 backdrop-blur-[2px]"
          onClick={() => setPreviewWorksheet(null)}
        >
          <div
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto border border-[#E2DDD4] bg-white p-8 text-[#1C1917] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b-2 border-[#0F6E73] pb-4">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-widest text-[#0F6E73]">
                  LectorIA · Ficha Pedagógica de Práctica
                </p>
                <h3 className="mt-1 font-serif text-xl font-bold text-[#1C1917]">
                  {student?.display_name || 'Estudiante'} ({student?.grade_level || 'Primaria'})
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setPreviewWorksheet(null)}
                aria-label="Cerrar vista previa"
                className="p-1 text-[#57534E] hover:text-[#1C1917] cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-5 space-y-5 text-sm">
              <div className="bg-[#FAF7F2] p-4">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#57534E]">
                  Indicaciones para la sesión
                </p>
                <p className="mt-1 font-serif text-sm text-[#1C1917]">
                  {previewWorksheet.plan?.instructions || previewWorksheet.instructions}
                </p>
                {previewWorksheet.plan?.objective && (
                  <p className="mt-2 text-xs text-[#57534E]">
                    <strong>Objetivo:</strong> {previewWorksheet.plan.objective}
                  </p>
                )}
              </div>

              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#57534E]">
                  Hallazgos pedagógicos considerados
                </p>
                {previewAssessment?.findings?.length > 0 ? (
                  <ul className="space-y-3">
                    {previewAssessment.findings.map((f, i) => (
                      <li
                        key={`${f.category}-${i}`}
                        className="border-l-4 border-[#0F6E73] pl-3 text-xs leading-relaxed"
                      >
                        <strong className="font-serif text-sm text-[#1C1917]">
                          {formatCategory(f.category)}:
                        </strong>{' '}
                        <span className="text-[#57534E]">{f.observation}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-[#57534E]">
                    Práctica general de lectoescritura y fluidez.
                  </p>
                )}
              </div>

              <div className="border-t border-dashed border-[#D6CEC2] pt-4">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#57534E]">
                  Espacio de práctica guiada en aula
                </p>
                <div className="mt-3 space-y-4">
                  <div className="h-6 border-b border-[#D6CEC2]" />
                  <div className="h-6 border-b border-[#D6CEC2]" />
                  <div className="h-6 border-b border-[#D6CEC2]" />
                </div>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-3 border-t border-[#E2DDD4] pt-4">
              <button
                type="button"
                onClick={() => setPreviewWorksheet(null)}
                className="px-4 py-2 text-xs font-medium text-[#57534E] hover:text-[#1C1917] cursor-pointer"
              >
                Cerrar
              </button>
              <button
                type="button"
                disabled={previewWorksheet.status !== 'ready' || isDownloading}
                onClick={() => onDownloadWorksheet(previewWorksheet.id)}
                className="inline-flex items-center gap-1.5 bg-[#0F6E73] px-4 py-2 text-xs font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] disabled:opacity-50 cursor-pointer"
              >
                <FileDown className="h-3.5 w-3.5" />
                Descargar PDF
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

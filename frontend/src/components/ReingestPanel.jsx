import { useState } from 'react';
import { AlertTriangle, CheckCircle2, Eye, UploadCloud } from 'lucide-react';
import { formatCategory } from '../utils/formatters';

const STATUS_LABELS = {
  draft: 'Borrador',
  awaiting_confirmation: 'Pendiente de revisión',
  confirmed: 'Validada',
};

export default function ReingestPanel({
  student,
  history,
  onSelectAssessment,
  onSubmitCompletedWorksheet,
  isSubmittingWorksheet,
}) {
  const [selectedWorksheetId, setSelectedWorksheetId] = useState('');
  const [completedFile, setCompletedFile] = useState(null);
  const [feedbackMsg, setFeedbackMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  const assessments = history?.assessments || [];
  const worksheets = history?.worksheets || [];

  const activeWorksheetId =
    selectedWorksheetId || (worksheets.length > 0 ? worksheets[0].id : '');

  async function handleReingest(e) {
    e.preventDefault();
    setFeedbackMsg('');
    setErrorMsg('');

    if (!activeWorksheetId) {
      setErrorMsg('No hay fichas generadas para este alumno.');
      return;
    }
    if (!completedFile) {
      setErrorMsg('Selecciona la ficha resuelta (PDF, JPG o PNG) para continuar.');
      return;
    }

    try {
      const res = await onSubmitCompletedWorksheet(activeWorksheetId, {
        file: completedFile,
        teacher_observations: '',
      });
      setCompletedFile(null);
      setFeedbackMsg(
        `Ficha "${res.file_name}" procesada. La IA generó una nueva entrada comparativa en el historial.`
      );
    } catch (err) {
      setErrorMsg(
        err?.response?.data?.error?.message ||
          err.message ||
          'No se pudo subir la ficha completada.'
      );
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-8 px-6 py-8 lg:px-10">
      <div className="border-b border-[#E2DDD4] pb-5 dark:border-[#2E2924]">
        <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Seguimiento y Reingesta · {student?.display_name || 'Alumno'}
        </h2>
        <p className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
          Sube la ficha resuelta (PDF o fotografía) para que la IA genere el informe comparativo de progreso.
        </p>
      </div>

      {/* Formulario enfocado únicamente en subir la ficha resuelta */}
      <form onSubmit={handleReingest} className="space-y-5 bg-[#EFECE6] p-6 dark:bg-[#1E1B18]">
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Ficha asociada
            </label>
            <select
              value={activeWorksheetId}
              onChange={(e) => setSelectedWorksheetId(e.target.value)}
              disabled={worksheets.length === 0}
              className="w-full border-b border-[#D6CEC2] bg-[#FAF7F2] px-3 py-2.5 text-xs font-medium text-[#1C1917] disabled:opacity-50 focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
            >
              {worksheets.length === 0 ? (
                <option value="">No hay fichas disponibles</option>
              ) : (
                worksheets.map((ws) => (
                  <option key={ws.id} value={ws.id}>
                    {ws.plan?.instructions || ws.instructions || 'Ficha'} ({new Date(ws.created_at).toLocaleDateString('es-ES')})
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Ficha resuelta (PDF, JPG o PNG)
            </label>
            <input
              type="file"
              accept=".pdf,image/jpeg,image/png"
              onChange={(e) => setCompletedFile(e.target.files?.[0] || null)}
              className="block w-full border-b border-[#D6CEC2] bg-[#FAF7F2] px-2 py-1.5 text-xs text-[#57534E] file:mr-3 file:border-0 file:bg-[#0F6E73] file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-[#FAF7F2] dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#A8A29E]"
            />
          </div>
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="flex items-center gap-2 border-l-4 border-[#C2410C] bg-[#FFEDD5] px-3 py-2 text-xs text-[#C2410C]"
          >
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {feedbackMsg && (
          <div className="flex items-center gap-2 border-l-4 border-[#0F6E73] bg-[#E0F2F1] px-3 py-2 text-xs font-medium text-[#0F6E73] dark:bg-teal-950/60 dark:text-teal-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{feedbackMsg}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={isSubmittingWorksheet || worksheets.length === 0}
          className="inline-flex items-center gap-2 bg-[#0F6E73] px-5 py-2.5 text-sm font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] disabled:opacity-45 cursor-pointer"
        >
          <UploadCloud className="h-4 w-4" />
          {isSubmittingWorksheet
            ? 'Generando informe comparativo...'
            : 'Subir ficha resuelta y comparar'}
        </button>
      </form>

      <hr className="border-[#E2DDD4] dark:border-[#2E2924]" />

      {/* Historial comparativo resultante */}
      <section className="space-y-3">
        <h3 className="font-serif text-lg font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Informes y evaluaciones del estudiante ({assessments.length})
        </h3>
        {assessments.length === 0 ? (
          <p className="text-xs text-[#57534E] dark:text-[#A8A29E]">
            Sin evaluaciones registradas todavía.
          </p>
        ) : (
          <ul className="divide-y divide-[#E2DDD4] dark:divide-[#2E2924]">
            {assessments.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3.5 text-xs"
              >
                <div>
                  <span className="font-serif text-sm font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
                    {formatCategory(item.findings?.[0]?.category) ||
                      'Evaluación de sesión'}
                  </span>
                  <span className="mx-2 text-[#D6CEC2]">·</span>
                  <span
                    className={`font-medium ${
                      item.status === 'confirmed'
                        ? 'border border-[#B2DFDB] bg-[#E0F2F1] px-2 py-0.5 text-[#0F6E73] dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300'
                        : 'text-[#C2410C] dark:text-amber-300'
                    }`}
                  >
                    {STATUS_LABELS[item.status] || item.status}
                  </span>
                  <span className="mx-2 text-[#D6CEC2]">·</span>
                  <span className="text-[#57534E] dark:text-[#A8A29E]">
                    {new Date(item.created_at).toLocaleString('es-ES')}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={() => onSelectAssessment(item)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-[#0F6E73] underline decoration-[#0F6E73]/40 underline-offset-4 hover:text-[#0A5256] dark:text-teal-300 cursor-pointer"
                >
                  <Eye className="h-3.5 w-3.5" />
                  Abrir en Cuaderno
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

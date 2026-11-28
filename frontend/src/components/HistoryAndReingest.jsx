import { useState } from 'react';
import { AlertTriangle, CheckCircle2, Eye, FileDown, UploadCloud } from 'lucide-react';

const STATUS_LABELS = {
  draft: 'Borrador',
  awaiting_confirmation: 'Pendiente de revisión',
  confirmed: 'Validada',
};

export default function HistoryAndReingest({
  history,
  onSelectAssessment,
  onDownloadWorksheet,
  onSubmitCompletedWorksheet,
  isSubmittingWorksheet,
}) {
  const [selectedWorksheetId, setSelectedWorksheetId] = useState('');
  const [completedFile, setCompletedFile] = useState(null);
  const [teacherObservations, setTeacherObservations] = useState('');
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
      setErrorMsg('No hay fichas disponibles para reingestar.');
      return;
    }
    if (!completedFile) {
      setErrorMsg('Selecciona el archivo de la ficha completada (PDF, JPG o PNG).');
      return;
    }

    try {
      const res = await onSubmitCompletedWorksheet(activeWorksheetId, {
        file: completedFile,
        teacher_observations: teacherObservations.trim(),
      });
      setCompletedFile(null);
      setTeacherObservations('');
      setFeedbackMsg(
        `Ficha "${res.file_name}" registrada. Se añadió una nueva entrada de seguimiento.`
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
    <div className="max-w-3xl space-y-8">
      <div>
        <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#F5F2EB]">
          Historial y reingesta de fichas
        </h2>
        <p className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
          Consulta evaluaciones anteriores, descarga fichas generadas o sube una ficha completada por el estudiante.
        </p>
      </div>

      <hr className="border-[#E5DFD5] dark:border-[#2E2924]" />

      {/* Lista de evaluaciones */}
      <section className="space-y-3">
        <h3 className="font-serif text-base font-semibold text-[#1C1917] dark:text-[#F5F2EB]">
          Evaluaciones registradas ({assessments.length})
        </h3>
        {assessments.length === 0 ? (
          <p className="text-xs text-[#57534E] dark:text-[#A8A29E]">
            Sin evaluaciones registradas todavía.
          </p>
        ) : (
          <ul className="divide-y divide-[#E5DFD5] dark:divide-[#2E2924]">
            {assessments.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
              >
                <div>
                  <span className="font-medium text-[#1C1917] dark:text-[#F5F2EB]">
                    {item.findings?.length || 0} hallazgo(s)
                  </span>
                  <span className="mx-2 text-[#D6CEC2]">·</span>
                  <span
                    className={`font-medium ${
                      item.status === 'confirmed'
                        ? 'text-[#15803D] dark:text-emerald-400'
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
                  className="inline-flex items-center gap-1 text-xs font-medium text-[#1E4D3B] underline decoration-[#1E4D3B]/40 underline-offset-4 hover:text-[#163A2C] dark:text-emerald-400 cursor-pointer"
                >
                  <Eye className="h-3.5 w-3.5" />
                  Abrir en revisión
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <hr className="border-[#E5DFD5] dark:border-[#2E2924]" />

      {/* Lista de fichas PDF */}
      <section className="space-y-3">
        <h3 className="font-serif text-base font-semibold text-[#1C1917] dark:text-[#F5F2EB]">
          Fichas PDF generadas ({worksheets.length})
        </h3>
        {worksheets.length === 0 ? (
          <p className="text-xs text-[#57534E] dark:text-[#A8A29E]">
            Sin fichas generadas todavía.
          </p>
        ) : (
          <ul className="divide-y divide-[#E5DFD5] dark:divide-[#2E2924]">
            {worksheets.map((ws) => (
              <li
                key={ws.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
              >
                <div className="min-w-0">
                  <p className="font-medium text-[#1C1917] dark:text-[#F5F2EB]">
                    {ws.instructions || 'Ficha personalizada'}
                  </p>
                  <p className="mt-0.5 text-[#57534E] dark:text-[#A8A29E]">
                    {ws.status === 'ready' ? 'Lista para descargar' : 'En preparación'} ·{' '}
                    {new Date(ws.created_at).toLocaleString('es-ES')}
                  </p>
                </div>

                <button
                  type="button"
                  disabled={ws.status !== 'ready'}
                  onClick={() => onDownloadWorksheet(ws.id)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-[#1E4D3B] underline decoration-[#1E4D3B]/40 underline-offset-4 hover:text-[#163A2C] disabled:opacity-40 dark:text-emerald-400 cursor-pointer"
                >
                  <FileDown className="h-3.5 w-3.5" />
                  Descargar PDF
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <hr className="border-[#E5DFD5] dark:border-[#2E2924]" />

      {/* Reingesta de ficha completada */}
      <section className="space-y-4">
        <h3 className="font-serif text-base font-semibold text-[#1C1917] dark:text-[#F5F2EB]">
          Subir ficha completada
        </h3>

        <form onSubmit={handleReingest} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
                Ficha asociada
              </label>
              <select
                value={activeWorksheetId}
                onChange={(e) => setSelectedWorksheetId(e.target.value)}
                disabled={worksheets.length === 0}
                className="w-full border-b border-[#D6CEC2] bg-[#F2EDE4]/50 px-3 py-2 text-xs font-medium text-[#1C1917] disabled:opacity-50 focus:border-[#1E4D3B] focus:outline-none dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#F5F2EB]"
              >
                {worksheets.length === 0 ? (
                  <option value="">No hay fichas disponibles</option>
                ) : (
                  worksheets.map((ws) => (
                    <option key={ws.id} value={ws.id}>
                      {ws.instructions || 'Ficha'} ({new Date(ws.created_at).toLocaleDateString('es-ES')})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
                Archivo resuelto (PDF, JPG o PNG)
              </label>
              <input
                type="file"
                accept=".pdf,image/jpeg,image/png"
                onChange={(e) => setCompletedFile(e.target.files?.[0] || null)}
                className="block w-full border-b border-[#D6CEC2] bg-[#F2EDE4]/50 px-2 py-1.5 text-xs text-[#57534E] file:mr-3 file:border-0 file:bg-[#1E4D3B] file:px-3 file:py-1 file:text-xs file:font-medium file:text-white dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#A8A29E]"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Observaciones tras la actividad
            </label>
            <textarea
              rows={2}
              value={teacherObservations}
              onChange={(e) => setTeacherObservations(e.target.value)}
              placeholder="Ej. Completó los ejercicios de sílabas trabadas con apoyo mínimo."
              className="w-full border-b border-[#D6CEC2] bg-[#F2EDE4]/50 px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:border-[#1E4D3B] focus:outline-none dark:border-[#3A342E] dark:bg-[#1E1B18] dark:text-[#F5F2EB]"
            />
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
            <div className="flex items-center gap-2 border-l-4 border-[#15803D] bg-[#F2EDE4] px-3 py-2 text-xs font-medium text-[#15803D] dark:bg-[#1E1B18] dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{feedbackMsg}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmittingWorksheet || worksheets.length === 0}
            className="inline-flex items-center gap-2 bg-[#1E4D3B] px-5 py-2.5 text-sm font-medium text-white transition hover:bg-[#163A2C] disabled:opacity-45 cursor-pointer"
          >
            <UploadCloud className="h-4 w-4" />
            {isSubmittingWorksheet
              ? 'Subiendo ficha...'
              : 'Subir ficha completada'}
          </button>
        </form>
      </section>
    </div>
  );
}

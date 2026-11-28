import { ArrowRight, BookOpen, UserPlus } from 'lucide-react';
import { formatCategory } from '../utils/formatters';

export default function StudentsDirectory({
  students,
  historiesByStudent,
  selectedStudentId,
  onSelectAndGoToNotebook,
  onOpenNewStudentModal,
}) {
  return (
    <div className="mx-auto max-w-5xl px-6 py-8 lg:px-10">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#E2DDD4] pb-5 dark:border-[#2E2924]">
        <div>
          <h2 className="font-serif text-2xl font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
            Directorio de estudiantes
          </h2>
          <p className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
            {students.length} alumno(s) registrados en el aula. Selecciona cualquiera para trabajar en el Cuaderno.
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenNewStudentModal}
          className="inline-flex items-center gap-2 bg-[#0F6E73] px-4 py-2.5 text-sm font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] cursor-pointer"
        >
          <UserPlus className="h-4 w-4" />
          Registrar nuevo alumno
        </button>
      </div>

      {students.length === 0 ? (
        <p className="py-8 text-sm text-[#57534E] dark:text-[#A8A29E]">
          No hay alumnos registrados todavía.
        </p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#E2DDD4] text-[11px] font-semibold uppercase tracking-wider text-[#57534E] dark:border-[#2E2924] dark:text-[#A8A29E]">
                <th className="py-3 pr-4">Nombre</th>
                <th className="py-3 pr-4">Grado</th>
                <th className="py-3 pr-4">Sesiones evaluadas</th>
                <th className="py-3 pr-4">Último patrón detectado</th>
                <th className="py-3 text-right">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2DDD4] dark:divide-[#2E2924]">
              {students.map((student) => {
                const studentHistory = historiesByStudent[student.id];
                const assessments = studentHistory?.assessments || [];
                const latestAssessment = assessments[0];
                const latestPattern =
                  formatCategory(latestAssessment?.findings?.[0]?.category) ||
                  (latestAssessment?.warnings?.length > 0 ||
                  latestAssessment?.unreadable_drawing_detected
                    ? 'Imagen sin texto legible'
                    : 'Sin sesiones evaluadas aún');
                const isActive = student.id === selectedStudentId;

                return (
                  <tr
                    key={student.id}
                    className={`transition-colors ${
                      isActive
                        ? 'bg-[#EFECE6]/70 dark:bg-[#1E1B18]'
                        : 'hover:bg-[#EFECE6]/40 dark:hover:bg-[#1E1B18]/60'
                    }`}
                  >
                    <td className="py-4 pr-4 font-medium text-[#1C1917] dark:text-[#FAF7F2]">
                      <div className="flex items-center gap-2">
                        <span>{student.display_name}</span>
                        {isActive && (
                          <span className="text-[11px] font-semibold text-[#0F6E73] dark:text-teal-300">
                            ● Activo
                          </span>
                        )}
                      </div>
                      {student.notes && (
                        <p className="mt-0.5 text-xs text-[#57534E] dark:text-[#A8A29E]">
                          {student.notes}
                        </p>
                      )}
                    </td>
                    <td className="py-4 pr-4 text-xs text-[#57534E] dark:text-[#A8A29E]">
                      {student.grade_level}
                    </td>
                    <td className="py-4 pr-4 text-xs font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
                      {assessments.length}
                    </td>
                    <td className="py-4 pr-4 font-serif text-xs italic text-[#57534E] dark:text-[#A8A29E]">
                      {latestPattern}
                    </td>
                    <td className="py-4 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectAndGoToNotebook(student.id)}
                        className="inline-flex items-center gap-1.5 bg-[#0F6E73] px-3 py-1.5 text-xs font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] cursor-pointer"
                      >
                        <BookOpen className="h-3.5 w-3.5" />
                        Ir al Cuaderno
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

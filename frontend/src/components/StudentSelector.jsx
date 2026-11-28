import { ChevronDown, UserPlus } from 'lucide-react';

export default function StudentSelector({
  students,
  selectedStudentId,
  onSelectStudent,
  onOpenNewStudentModal,
}) {
  const selectedStudent = students.find((s) => s.id === selectedStudentId);

  return (
    <div className="border-b border-[#E2DDD4] pb-4 dark:border-[#2E2924]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-widest text-[#57534E] dark:text-[#A8A29E]">
          Alumno activo
        </span>

        <button
          type="button"
          onClick={onOpenNewStudentModal}
          className="inline-flex items-center gap-1.5 border border-[#D6CFC2] bg-[#FAF7F2] px-3 py-1.5 text-xs font-medium text-[#1C1917] transition hover:bg-[#E5DFD5] dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2] dark:hover:bg-[#2E2924] cursor-pointer"
        >
          <UserPlus className="h-3.5 w-3.5 text-[#722F37] dark:text-rose-300" />
          Registrar alumno
        </button>
      </div>

      <div className="relative mt-2.5">
        <select
          aria-label="Seleccionar alumno"
          value={selectedStudentId}
          onChange={(e) => onSelectStudent(e.target.value)}
          className="w-full appearance-none border-b border-[#D6CEC2] bg-[#FAF7F2] px-3 py-2 pr-8 text-sm font-medium text-[#1C1917] focus:border-[#722F37] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2] cursor-pointer"
        >
          {students.map((student) => (
            <option key={student.id} value={student.id}>
              {student.display_name} ({student.grade_level})
            </option>
          ))}
        </select>
        <ChevronDown className="pointer-events-none absolute top-2.5 right-2.5 h-4 w-4 text-[#57534E] dark:text-[#A8A29E]" />
      </div>

      {selectedStudent?.notes && (
        <p className="mt-2 font-serif text-xs italic text-[#57534E] dark:text-[#A8A29E]">
          “{selectedStudent.notes}”
        </p>
      )}
    </div>
  );
}

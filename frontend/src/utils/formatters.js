/**
 * Formatea identificadores de categoría en snake_case (ej. "estructura_textual")
 * a texto legible con espacios y mayúscula inicial ("Estructura textual").
 */
export function formatCategory(category) {
  if (!category) return '';
  const spaced = String(category).replace(/_/g, ' ').trim();
  if (!spaced) return '';
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

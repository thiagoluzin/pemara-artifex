export function photoError(file: File) {
  if (!/\.(jpg|jpeg|png|webp)$/i.test(file.name)) return 'Escolha uma foto JPG, PNG ou WebP.'
  if (!file.size) return 'O arquivo está vazio. Escolha outra foto.'
  if (file.size > 256 * 1024 * 1024) return 'O arquivo ultrapassa o limite de 256 MiB.'
  return ''
}

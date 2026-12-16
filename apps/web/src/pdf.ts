// PDFs drawn here (pdf.js, as pdfcat draws them), read by ranges from the file's address on the server: a first page small, for the
// grid; every page, for the quick look
import * as pdfjs from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

pdfjs.GlobalWorkerOptions.workerSrc = worker
type Doc = Awaited<ReturnType<typeof pdfjs.getDocument>['promise']>
const open = (url: string) => pdfjs.getDocument({ url, disableAutoFetch: true, disableStream: true, rangeChunkSize: 1 << 16, withCredentials: false })

/** A page drawn to a picture this wide (a blob: address) */
async function draw(doc: Doc, number: number, width: number): Promise<string> {
  const page = await doc.getPage(number), at = page.getViewport({ scale: 1 }), scale = (width * Math.min(2, devicePixelRatio || 1)) / at.width
  const view = page.getViewport({ scale }), canvas = document.createElement('canvas')
  canvas.width = Math.ceil(view.width); canvas.height = Math.ceil(view.height)
  await page.render({ canvas, canvasContext: canvas.getContext('2d')!, viewport: view }).promise
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/png'))
  return blob ? URL.createObjectURL(blob) : canvas.toDataURL()
}
/** Its first page, small */
export async function firstPage(url: string, width: number): Promise<string | null> {
  const task = open(url)
  try { return await draw(await task.promise, 1, width) } catch { return null } finally { void task.destroy() }
}
/** Its first page's size, turned as it's shown */
export async function sizeOf(url: string): Promise<{ w: number; h: number }> {
  const task = open(url)
  try { const at = (await (await task.promise).getPage(1)).getViewport({ scale: 1 }); return { w: at.width, h: at.height } } finally { void task.destroy() }
}
/** A PDF opened, its pages drawn as they're asked for */
export async function pagesOf(url: string) {
  const task = open(url), doc = await task.promise
  return {
    count: doc.numPages, page: (n: number, width: number) => draw(doc, n, width), close: () => void task.destroy(),
    info: async () => { const m = await doc.getMetadata().catch(() => null); return (m?.info ?? {}) as Record<string, unknown> },
  }
}

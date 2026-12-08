export const COVER_MIN_SIDE = 1400
export const COVER_MAX_SIDE = 3000

export type CoverErrorCode = 'not_square' | 'out_of_range'

export interface CoverValidationResult {
  ok: boolean
  code?: CoverErrorCode
  message?: string
}

export interface ImageDimensions {
  width: number
  height: number
}

/**
 * Mirrors the iTunes cover rules enforced by the API: the image must be square
 * and each side must be between 1400 and 3000 pixels.
 */
export function validateCoverDimensions(width: number, height: number): CoverValidationResult {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) {
    return { ok: false, code: 'out_of_range', message: '无法读取封面尺寸，请重新选择图片。' }
  }
  if (width !== height) {
    return {
      ok: false,
      code: 'not_square',
      message:
        '封面必须是正方形，当前为 ' +
        width +
        '×' +
        height +
        '。请重新裁剪后再上传。',
    }
  }
  if (width < COVER_MIN_SIDE || width > COVER_MAX_SIDE) {
    return {
      ok: false,
      code: 'out_of_range',
      message:
        '封面边长需在 ' +
        COVER_MIN_SIDE +
        '–' +
        COVER_MAX_SIDE +
        ' 像素之间，当前为 ' +
        width +
        ' 像素。',
    }
  }
  return { ok: true }
}

/** Read intrinsic dimensions without uploading the file anywhere. */
export function readImageDimensions(file: File): Promise<ImageDimensions> {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file)
    const image = new Image()
    image.onload = () => {
      URL.revokeObjectURL(objectUrl)
      resolve({ width: image.naturalWidth, height: image.naturalHeight })
    }
    image.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('unreadable image'))
    }
    image.src = objectUrl
  })
}

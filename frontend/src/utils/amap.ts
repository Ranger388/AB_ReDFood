export interface AmapMap {
  add(overlay: unknown): void
  remove(overlay: unknown): void
  setCenter(center: [number, number]): void
  setFitView(
    overlays: unknown[],
    immediately?: boolean,
    avoid?: number[],
    maxZoom?: number,
  ): void
  setZoom(zoom: number): void
  destroy(): void
}

export interface AmapMarker {
  on(event: 'click', handler: () => void): void
  setMap(map: AmapMap | null): void
}

export interface AmapNamespace {
  Map: new (
    container: HTMLElement | string,
    options: Record<string, unknown>,
  ) => AmapMap
  Marker: new (options: Record<string, unknown>) => AmapMarker
  Polyline: new (options: Record<string, unknown>) => unknown
  Pixel: new (x: number, y: number) => unknown
}

declare global {
  interface Window {
    AMap?: AmapNamespace
    _AMapSecurityConfig?: { securityJsCode: string }
  }
}

let pending: Promise<AmapNamespace> | null = null

export function amapKey(): string {
  return (import.meta.env.VITE_AMAP_JS_KEY as string | undefined)?.trim() ?? ''
}

export function hasAmapKey(): boolean {
  return Boolean(amapKey())
}

export function loadAmap(): Promise<AmapNamespace> {
  if (window.AMap) return Promise.resolve(window.AMap)
  if (pending) return pending
  const key = amapKey()
  if (!key) {
    return Promise.reject(new Error('VITE_AMAP_JS_KEY 未配置'))
  }
  const securityCode = (
    import.meta.env.VITE_AMAP_JS_SECURITY_CODE as string | undefined
  )?.trim()
  if (securityCode) {
    window._AMapSecurityConfig = { securityJsCode: securityCode }
  }
  pending = new Promise<AmapNamespace>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${encodeURIComponent(key)}`
    script.async = true
    script.onload = () => {
      if (window.AMap) resolve(window.AMap)
      else reject(new Error('高德 JS API 加载后未暴露 AMap'))
    }
    script.onerror = () => reject(new Error('高德 JS API 加载失败'))
    document.head.appendChild(script)
  })
  pending.catch(() => {
    pending = null
  })
  return pending
}

import { useLayoutEffect } from 'react';
import type { RefObject } from 'react';
import type { Step } from './model';

type Segment = { path: SVGPathElement; length: number };

function measureRoute(svg: SVGSVGElement, edgeIds: string[]): Segment[] {
  if (!edgeIds.length) return [];
  const paths = new Map(
    Array.from(svg.querySelectorAll<SVGPathElement>('.topology-edges [data-edge-id]'))
      .map(path => [path.dataset.edgeId, path]),
  );
  const route: Segment[] = [];
  for (const id of edgeIds) {
    const path = paths.get(id);
    if (!path) return [];
    try {
      const length = path.getTotalLength();
      if (!Number.isFinite(length)) return [];
      if (length > 0) route.push({ path, length });
    } catch {
      return [];
    }
  }
  return route;
}

function sampleRoute(route: Segment[], distance: number) {
  for (let index = 0; index < route.length; index++) {
    const segment = route[index];
    if (distance <= segment.length || index === route.length - 1) {
      try {
        const point = segment.path.getPointAtLength(Math.min(segment.length, Math.max(0, distance)));
        return Number.isFinite(point.x) && Number.isFinite(point.y) ? point : undefined;
      } catch {
        return undefined;
      }
    }
    distance -= segment.length;
  }
}

export function useTopologyPlayback(
  step: Step | undefined,
  marker: RefObject<SVGCircleElement | null>,
  interval: number,
  onComplete: () => void,
) {
  useLayoutEffect(() => {
    if (!step) return;
    const packet = marker.current;
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const startedAt = performance.now();
    let route: Segment[] | undefined;
    let frame: number | undefined;
    let timer: number | undefined;

    const cancel = () => {
      if (frame !== undefined) window.cancelAnimationFrame(frame);
      if (timer !== undefined) window.clearTimeout(timer);
      frame = undefined;
      timer = undefined;
      packet?.setAttribute('visibility', 'hidden');
    };

    const schedule = () => {
      cancel();
      if (!preference.matches && packet?.ownerSVGElement) {
        route ??= measureRoute(packet.ownerSVGElement, step.edgeIds);
        const length = route.reduce((total, segment) => total + segment.length, 0);
        if (route.length && Number.isFinite(length)) {
          const segments = route;
          const tick = (now: number) => {
            const progress = Math.min(1, Math.max(0, (now - startedAt) / interval));
            const point = sampleRoute(segments, length * progress);
            if (point) {
              packet.setAttribute('cx', String(point.x));
              packet.setAttribute('cy', String(point.y));
              packet.setAttribute('visibility', 'visible');
            } else {
              packet.setAttribute('visibility', 'hidden');
            }
            if (progress === 1) {
              frame = undefined;
              onComplete();
            } else {
              frame = window.requestAnimationFrame(tick);
            }
          };
          frame = window.requestAnimationFrame(tick);
          return;
        }
      }
      timer = window.setTimeout(onComplete, Math.max(0, interval - (performance.now() - startedAt)));
    };

    preference.addEventListener('change', schedule);
    schedule();
    return () => {
      preference.removeEventListener('change', schedule);
      cancel();
    };
  }, [step, marker, interval, onComplete]);
}

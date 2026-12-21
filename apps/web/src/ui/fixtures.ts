/** Named states for a component: `default` and one hostile case are required (dev-frontend). */
export type Fixtures<P> = { default: P; hostile: P } & Record<string, P>;

export const noop = (): void => undefined;

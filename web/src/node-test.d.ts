// Just enough types for the tests to type-check. The full Node types (@types/node) are not on the
// allowed package list, so only the few functions the tests call are declared here.
declare module 'node:test' {
  export function test(name: string, fn: () => void): void
}
declare module 'node:assert/strict' {
  const assert: {
    equal(actual: unknown, expected: unknown, message?: string): void
    deepEqual(actual: unknown, expected: unknown, message?: string): void
    ok(value: unknown, message?: string): void
  }
  export default assert
}

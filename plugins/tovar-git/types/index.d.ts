export type Auto = boolean

declare module 'claude-code' {
  interface PluginState {
    'tovar-git': { auto: Auto }
  }
}

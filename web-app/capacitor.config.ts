import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'com.zhixue.learning',
  appName: '智学平台',
  webDir: 'dist',
  server: {
    androidScheme: process.env.CAPACITOR_ANDROID_SCHEME === 'http' ? 'http' : 'https',
  },
  android: {
    allowMixedContent: false,
  },
}

export default config

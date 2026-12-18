// Android emulator only. The address maps to the development host's loopback.
export const environment = {
  mobile: true,
  production: false,
  apiUrl: 'http://10.0.2.2:3000/api',
} as const;

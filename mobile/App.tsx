/**
 * Kurt mobile app — thin client over kurt/saas's hosted API, same contract
 * as web/ and extension/ (see web/src/api-client/client.ts). This is a
 * Phase 4 scaffold: signup/login + chat only. IAP (App Store/Play/Huawei
 * AppGallery) is not wired in yet — see mobile/README.md.
 *
 * @format
 */

import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, StatusBar, StyleSheet, useColorScheme, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { ApiError, Tenant, createKurtClient } from '../web/src/api-client/client';
import { asyncStorageTokenStore } from './src/tokenStore';
import AuthScreen from './src/AuthScreen';
import ChatScreen from './src/ChatScreen';

// Inlined by Babel. Local simulator and emulator builds can omit the setting.
declare const __KURT_API_ORIGIN__: string | null;
const apiOrigin = __KURT_API_ORIGIN__ ??
  (Platform.OS === 'android' ? 'http://10.0.2.2:8099' : 'http://localhost:8099');
const client = createKurtClient({ baseUrl: apiOrigin, tokenStore: asyncStorageTokenStore });

function KurtApp() {
  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [checkedSession, setCheckedSession] = useState(false);

  useEffect(() => {
    client
      .me()
      .then((response) => setTenant(response.tenant))
      .catch(() => setTenant(null))
      .finally(() => setCheckedSession(true));
  }, []);

  if (!checkedSession) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator />
      </View>
    );
  }

  if (!tenant) {
    return <AuthScreen client={client} onAuthenticated={setTenant} />;
  }

  return (
    <ChatScreen
      client={client}
      tenant={tenant}
      onLogout={async () => {
        try {
          await client.logout();
        } catch (error) {
          if (!(error instanceof ApiError)) throw error;
        }
        setTenant(null);
      }}
    />
  );
}

export default function App() {
  const isDarkMode = useColorScheme() === 'dark';
  return (
    <SafeAreaProvider>
      <StatusBar barStyle={isDarkMode ? 'light-content' : 'dark-content'} />
      <KurtApp />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, justifyContent: 'center', alignItems: 'center', backgroundColor: '#0f0f14' },
});

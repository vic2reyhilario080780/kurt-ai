module.exports = function (api) {
  const production = api.env('production');
  const configured = api.cache.using(() => process.env.KURT_MOBILE_API_URL ?? '');
  const url = configured ? new URL(configured) : null;
  if ((production && !url) || (url && (url.protocol !== 'https:' ||
      url.username || url.password || url.pathname !== '/' || url.search || url.hash))) {
    throw new Error('Set KURT_MOBILE_API_URL to an HTTPS origin for a release build.');
  }

  return {
    presets: ['module:@react-native/babel-preset'],
    plugins: [({ types }) => ({
      visitor: {
        ReferencedIdentifier(path) {
          if (path.node.name === '__KURT_API_ORIGIN__') {
            path.replaceWith(url ? types.stringLiteral(url.origin) : types.nullLiteral());
          }
        },
      },
    })],
  };
};

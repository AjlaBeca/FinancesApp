import nodeAdapter from '@sveltejs/adapter-node';
import staticAdapter from '@sveltejs/adapter-static';

export default {
  kit: {
    adapter: {
      name: 'together-web-and-desktop',
      async adapt(builder) {
        await nodeAdapter().adapt(builder);
        // The desktop host serves /api itself; it needs no Node proxy or SSR.
        await staticAdapter({ pages:'desktop-build', assets:'desktop-build', fallback:'index.html' }).adapt(builder);
      }
    }
  }
};

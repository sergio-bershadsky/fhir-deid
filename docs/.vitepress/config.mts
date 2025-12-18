import { defineConfig } from 'vitepress'
import { withMermaid } from 'vitepress-plugin-mermaid'

export default withMermaid(defineConfig({
  title: "Xmas2025 Knowledge Base",
  description: "Documentation and knowledge base for Aidbox FHIR project",

  // Domain configuration
  base: '/',
  head: [
    ['link', { rel: 'canonical', href: 'https://docs.bershadsky.dev' }]
  ],

  // Dev server configuration
  vite: {
    server: {
      allowedHosts: ['docs.bershadsky.dev']
    }
  },

  ignoreDeadLinks: [
    /^http:\/\/localhost/
  ],

  themeConfig: {
    nav: [
      { text: 'About', link: '/' },
      {
        text: 'Research',
        items: [
          { text: 'Context', link: '/context' },
          { text: 'FHIR Personal Data', link: '/fhir-personal-data' },
          { text: 'De-identification', link: '/deidentification' },
          { text: 'Use Cases', link: '/use-cases' },
          { text: 'Unstructured Data', link: '/unstructured-data' }
        ]
      },
      {
        text: 'Proposals',
        items: [
          { text: 'Proposal A - Batch', link: '/proposal-a' },
          { text: 'Proposal B - Proxy', link: '/proposal-b' },
          { text: 'Proposal C - Vault', link: '/proposal-c' },
          { text: 'Proposal D - Extension', link: '/proposal-d' },
          { text: 'Comparison', link: '/comparison' }
        ]
      },
      {
        text: 'Market',
        items: [
          { text: 'Target Market', link: '/target-market' },
          { text: 'Startups', link: '/startups' },
          { text: 'Investor Pitch', link: '/investor-pitch' },
          { text: 'Inbound Marketing', link: '/inbound-marketing' },
          { text: 'Outbound Marketing', link: '/outbound-marketing' }
        ]
      }
    ],

    socialLinks: [
      { icon: 'github', link: 'https://github.com/healthsamurai' }
    ],

    search: {
      provider: 'local'
    }
  },

  // Mermaid configuration - neutral theme for light/dark mode
  mermaid: {
    theme: 'neutral'
  },
  mermaidPlugin: {
    class: 'mermaid'
  }
}))

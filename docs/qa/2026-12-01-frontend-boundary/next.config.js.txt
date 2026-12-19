const path = require('node:path');
const tutor = "<repo>/upstream/deeptutor/web";
const classroom = "<repo>/upstream/openmaic";
module.exports = {
  experimental: {externalDir:true, optimizePackageImports:['@openmaic/storage']},
  typescript: {ignoreBuildErrors:true}, // Compile-only probe: no semantic/runtime acceptance.
  webpack(config, {webpack}) {
    config.resolve.alias = {...config.resolve.alias, "@tutor":tutor, "@classroom":classroom};
    config.plugins.push(new webpack.NormalModuleReplacementPlugin(/^@\//, resource => {
      const context = resource.context.replaceAll('\\','/');
      const base = context.startsWith(classroom) ? classroom : context.startsWith(tutor) ? tutor : null;
      if(base) resource.request = path.join(base,resource.request.slice(2));
    }));
    return config;
  },
};

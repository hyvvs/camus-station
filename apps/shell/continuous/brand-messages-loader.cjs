const {brandMessages}=require('./brand-messages.cjs');
module.exports=function(source){this.cacheable?.();return JSON.stringify(brandMessages(JSON.parse(source)));};

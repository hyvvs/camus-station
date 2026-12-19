import {CO_WRITER_SAMPLE_TEMPLATE as original} from '@native-tutor-starter-template';
import adapter from './brand-prose.cjs';
// Only initial built-in prose; original code examples and existing pages retain bytes.
export const CO_WRITER_SAMPLE_TEMPLATE=adapter.brandProse(original,{starter:true});

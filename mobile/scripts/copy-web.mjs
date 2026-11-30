// ../index.html 을 앱 안에 넣는다. 데이터(data/)와 API는 배포된 사이트에서 받으므로 복사하지 않는다.
import { mkdirSync, copyFileSync } from 'node:fs';
mkdirSync('www', { recursive: true });
copyFileSync('../index.html', 'www/index.html');
console.log('copied ../index.html -> www/index.html');

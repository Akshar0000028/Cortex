import {Link as RouterLink} from 'react-router-dom';

export default function Link({href, ...props}) {
  return <RouterLink to={href} {...props} />;
}

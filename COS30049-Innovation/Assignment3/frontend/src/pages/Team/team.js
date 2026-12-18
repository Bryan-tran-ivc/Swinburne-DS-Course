import huy from '../../assets/team/huy.jpg'
import nghi from '../../assets/team/nghi.jpg'
import minh from '../../assets/team/minh.jpg'
import hy from '../../assets/team/hy.jpg'

// Responsibilities from the project management plan, section 2.1.
export const TEAM = [
  { name: 'Tran Quang Huy', photo: huy, position: '72% center', role: 'Team leader and data science lead',
    focus: ['Data preparation', 'Evaluation', 'Project coordination'] },
  { name: 'Chau Chanh Nghi', photo: nghi, position: 'center 28%', role: 'Machine learning lead',
    focus: ['Transaction features', 'Model thresholds', 'Explanation language model'] },
  { name: 'Le Thanh Hoang Minh', photo: minh, position: 'center 32%', role: 'Backend and integration lead',
    focus: ['FastAPI backend', 'Model serving', 'Transaction replay'] },
  { name: 'Ngo Gia Hy', photo: hy, position: 'center 34%', role: 'Design and frontend lead',
    focus: ['Analyst interface', 'Interactive charts', 'Usability testing'] },
]

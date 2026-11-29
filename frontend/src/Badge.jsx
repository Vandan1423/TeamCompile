import { STATUS } from "./data";

export default function Badge({ status }) {
    return (
        <span className="badge" style={{ background: STATUS[status].color }}>
            {STATUS[status].label}
        </span>
    );
}

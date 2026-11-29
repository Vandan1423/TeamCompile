export default function Problems({ problems }) {
    if (problems.length === 0) {
        return <p className="fix">No problems found</p>;
    }
    return problems.map((problem, index) => (
        <div key={index} className="problem">
            <div>{problem.message}</div>
            <div className="fix">Fix: {problem.fix}</div>
        </div>
    ));
}

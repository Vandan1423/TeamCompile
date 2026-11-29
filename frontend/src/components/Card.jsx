export default function Card({id, action, details, findings}){
    return(
        <>
            <div className="card">
                <p><b>Invoice ID</b> : {id}</p>
                <p><b>Action</b> : {action}</p>
                <p><b>details</b> : {details}</p>
                <p><b>Findings</b> : {findings}</p>
            </div>
        </>
    )
}